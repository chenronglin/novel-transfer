#!/usr/bin/env python3
"""
文档导出器测试脚本
测试修改后的 DocumentExporter 类的导出功能
验证去掉世界观等信息后的导出结果
"""

import asyncio
import sys
import os

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import settings
from app.models.project import Project
from app.models.chapter import Chapter
from app.models.translation import Translation
from app.core.document_exporter import DocumentExporter
from tortoise import Tortoise
import logging

# 配置日志
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


async def setup_database():
    """初始化数据库连接"""
    await Tortoise.init(
        db_url=settings.database_url,
        modules={"models": ["app.models"]},
    )
    logger.info("数据库连接已建立")


async def cleanup_database():
    """关闭数据库连接"""
    await Tortoise.close_connections()
    logger.info("数据库连接已关闭")


async def test_exporter():
    """测试文档导出器"""
    try:
        # 初始化导出器
        exporter = DocumentExporter()
        logger.info("文档导出器初始化完成")

        # 定义测试项目
        test_projects = [{"project_id": "7fde9d49-6971-4172-80f6-be2bc5d61ef4", "description": "中翻英项目", "test_languages": ["en"]}, {"project_id": "da221921-78c9-4d19-a061-a8d5ff2cb550", "description": "英翻小语种项目", "test_languages": ["de", "fr", "es"]}]

        for project_info in test_projects:
            project_id = project_info["project_id"]
            description = project_info["description"]
            test_languages = project_info["test_languages"]

            logger.info(f"\n{'=' * 60}")
            logger.info(f"开始测试 {description}")
            logger.info(f"项目ID: {project_id}")
            logger.info(f"{'=' * 60}")

            # 检查项目是否存在
            project = await Project.get_or_none(id=project_id)
            if not project:
                logger.error(f"项目 {project_id} 不存在，跳过测试")
                continue

            logger.info(f"找到项目: {project.name}")
            logger.info(f"项目类型: {project.genre}")
            logger.info(f"源语言: {project.source_language}")

            # 检查章节数据
            chapters = await Chapter.filter(project_id=project_id).order_by("chapter_number")
            if not chapters:
                logger.error(f"项目 {project_id} 没有章节数据，跳过测试")
                continue

            logger.info(f"找到 {len(chapters)} 个章节")
            chapter_ids = [ch.id for ch in chapters]

            # 测试各种语言的导出
            for language in test_languages:
                logger.info(f"\n{'-' * 40}")
                logger.info(f"测试导出 {language.upper()} 版本")
                logger.info(f"{'-' * 40}")

                # 检查该语言的翻译数据
                translations = await Translation.filter(chapter_id__in=chapter_ids, target_language=language, status="completed").all()

                if translations:
                    logger.info(f"找到 {len(translations)} 个已完成的 {language.upper()} 翻译")

                    # 导出文档
                    result = await exporter.export_project_translation(project_id=project_id, target_language=language, output_dir="storage/exports", filename=f"{project_id}_{language}_test.docx")

                    if result.success:
                        logger.info(f"✅ {language.upper()} 版本导出成功")
                        logger.info(f"输出文件: {result.output_path}")
                        logger.info(f"总章节: {result.chapter_count}")
                        logger.info(f"已翻译章节: {result.translated_chapters}")
                        logger.info(f"项目名称: {result.metadata['project_name']}")
                        logger.info(f"文件大小: {result.metadata['file_size']} 字节")

                        # 检查文件是否真实存在
                        if os.path.exists(result.output_path):
                            logger.info(f"✅ 导出文件确认存在: {result.output_path}")
                        else:
                            logger.error(f"❌ 导出文件不存在: {result.output_path}")
                    else:
                        logger.error(f"❌ {language.upper()} 版本导出失败: {result.error_message}")
                else:
                    logger.warning(f"没有找到已完成的 {language.upper()} 翻译，跳过导出")

            # 测试获取该项目的导出统计信息
            logger.info(f"\n{'-' * 40}")
            logger.info(f"获取 {description} 导出统计信息")
            logger.info(f"{'-' * 40}")

            stats = await exporter.get_export_stats(project_id)
            if "error" not in stats:
                logger.info("✅ 导出统计信息获取成功")
                logger.info(f"项目名称: {stats['project_name']}")
                logger.info(f"总章节数: {stats['total_chapters']}")
                logger.info("语言完成度统计:")
                for lang, lang_stats in stats["language_stats"].items():
                    completion_rate = lang_stats["completion_rate"]
                    logger.info(f"  - {lang.upper()}: {lang_stats['translated_chapters']}/{lang_stats['total_chapters']} ({completion_rate:.1f}%)")
            else:
                logger.error(f"❌ 获取统计信息失败: {stats['error']}")

        logger.info(f"\n{'=' * 60}")
        logger.info("🎉 文档导出器测试完成！")
        logger.info(f"{'=' * 60}")

        # 列出所有生成的文件
        export_dir = "storage/exports"
        if os.path.exists(export_dir):
            files = [f for f in os.listdir(export_dir) if f.endswith(".docx")]
            if files:
                logger.info(f"\n生成的导出文件 ({len(files)} 个):")
                for file in sorted(files):
                    file_path = os.path.join(export_dir, file)
                    file_size = os.path.getsize(file_path)
                    logger.info(f"  - {file} ({file_size} 字节)")
            else:
                logger.warning("导出目录中没有找到 .docx 文件")
        else:
            logger.warning("导出目录不存在")

    except Exception as e:
        logger.error(f"测试过程中发生错误: {str(e)}")
        raise


async def main():
    """主函数"""
    try:
        # 初始化数据库
        await setup_database()

        # 执行测试
        await test_exporter()

    except Exception as e:
        logger.error(f"测试失败: {str(e)}")
        return 1
    finally:
        # 清理数据库连接
        await cleanup_database()

    return 0


if __name__ == "__main__":
    # 运行测试
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
