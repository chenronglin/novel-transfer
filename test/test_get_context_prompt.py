#!/usr/bin/env python3
"""
测试 Chapter.get_context_prompt 函数
使用指定项目ID测试前4章的上下文提示词生成
"""

import asyncio
import sys
import os

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import settings
from app.models.project import Project
from app.models.chapter import Chapter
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


async def test_get_context_prompt():
    """测试 get_context_prompt 函数"""
    try:
        # 使用指定的项目ID
        project_id = "7fde9d49-6971-4172-80f6-be2bc5d61ef4"
        logger.info(f"测试项目ID: {project_id}")

        # 检查项目是否存在
        project = await Project.get_or_none(id=project_id)
        if not project:
            logger.error(f"项目 {project_id} 不存在，无法进行测试")
            return

        logger.info(f"找到项目: {project.name}")
        logger.info(f"项目类型: {project.genre}")
        logger.info(f"源语言: {project.source_language}")
        logger.info(f"目标语言: {project.target_languages}")

        # 获取项目的前4章（包含关联数据）
        chapters = await Chapter.filter(project_id=project_id).order_by("chapter_number").limit(4).prefetch_related("project").all()

        if not chapters:
            logger.error(f"项目 {project_id} 没有章节数据，无法进行测试")
            return

        logger.info(f"找到 {len(chapters)} 个章节，开始测试 get_context_prompt 函数")

        # 测试每个章节的 get_context_prompt 函数
        for i, chapter in enumerate(chapters, 1):
            logger.info(f"\n{'=' * 60}")
            logger.info(f"测试第 {chapter.chapter_number} 章: {chapter.title or '无标题'}")
            logger.info(f"原文长度: {len(chapter.original_text) if chapter.original_text else 0} 字符")
            logger.info(f"摘要长度: {len(chapter.summary) if chapter.summary else 0} 字符")
            logger.info(f"{'=' * 60}")

            try:
                # 调用 get_context_prompt 函数
                context_prompt = await chapter.get_context_prompt()

                logger.info("✅ 成功生成上下文提示词")
                logger.info(f"提示词总长度: {len(context_prompt)} 字符")

                # 显示生成的上下文提示词
                logger.info(f"\n--- 第 {chapter.chapter_number} 章的上下文提示词 ---")
                print(context_prompt)
                logger.info("--- 上下文提示词结束 ---")

                # 分析提示词内容
                sections = context_prompt.split("##")
                logger.info("\n📊 提示词分析:")
                logger.info(f"  - 包含 {len(sections) - 1} 个主要段落")

                section_titles = []
                for section in sections[1:]:  # 跳过第一个空段落
                    title_line = section.strip().split("\n")[0].strip()
                    section_titles.append(title_line)

                logger.info(f"  - 段落标题: {', '.join(section_titles)}")

                # 检查关键段落
                if "翻译规则" in context_prompt:
                    logger.info("  ✅ 包含翻译规则")
                if "角色翻译映射" in context_prompt:
                    logger.info("  ✅ 包含角色映射")
                if "术语翻译映射" in context_prompt:
                    logger.info("  ✅ 包含术语映射")
                if "世界观设定" in context_prompt:
                    logger.info("  ✅ 包含世界观设定")
                if "前面章节信息" in context_prompt:
                    logger.info("  ✅ 包含前面章节信息")

            except Exception as e:
                logger.error(f"❌ 生成上下文提示词失败: {str(e)}")
                logger.error(f"错误详情: {type(e).__name__}: {e}")

        logger.info("\n🎉 get_context_prompt 函数测试完成！")

    except Exception as e:
        logger.error(f"测试过程中发生错误: {str(e)}")
        raise


async def main():
    """主函数"""
    try:
        await setup_database()
        await test_get_context_prompt()
    except Exception as e:
        logger.error(f"测试失败: {str(e)}")
        return 1
    finally:
        await cleanup_database()
    return 0


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
