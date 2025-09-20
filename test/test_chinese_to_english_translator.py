#!/usr/bin/env python3
"""
中译英翻译器测试脚本
测试修改后的 ChineseToEnglishTranslator 类的翻译功能
验证新的架构和质量检查功能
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
from app.core.chinese_to_english_translator import ChineseToEnglishTranslator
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


async def test_translator():
    """测试中译英翻译器 - 使用真实数据"""
    try:
        # 初始化翻译器
        translator = ChineseToEnglishTranslator()
        logger.info("中译英翻译器初始化完成")

        # 使用真实的项目数据
        project_id = "7fde9d49-6971-4172-80f6-be2bc5d61ef4"
        logger.info("使用真实项目进行测试")
        logger.info(f"项目ID: {project_id}")

        # 检查项目是否存在
        project = await Project.get_or_none(id=project_id)
        if not project:
            logger.error(f"项目 {project_id} 不存在，无法进行测试")
            return

        logger.info(f"找到项目: {project.name}")
        logger.info(f"项目类型: {project.genre}")
        logger.info(f"源语言: {project.source_language}")

        # 获取项目的章节
        chapters = await Chapter.filter(project_id=project_id).order_by("chapter_number").limit(2).all()

        if not chapters:
            logger.error(f"项目 {project_id} 没有章节数据，无法进行测试")
            return

        logger.info(f"找到 {len(chapters)} 个章节，将测试前2个章节")

        # 测试翻译章节
        for chapter in chapters:
            logger.info(f"\n{'=' * 50}")
            logger.info(f"开始测试翻译第 {chapter.chapter_number} 章")
            logger.info(f"章节标题: {chapter.title}")
            logger.info(f"原文长度: {len(chapter.original_text) if chapter.original_text else 0} 字符")
            logger.info(f"{'=' * 50}")

            if not chapter.original_text:
                logger.warning(f"第 {chapter.chapter_number} 章没有原文内容，跳过翻译")
                continue

            try:
                # 执行翻译
                result = await translator.translate_chapter(
                    project_id=project_id,
                    chapter_number=chapter.chapter_number,
                    ai_model="gpt-5-mini",
                    temperature=0.7,
                    enable_optimization=True,
                )

                logger.info(f"翻译结果:")
                logger.info(f"  - 章节号: {result['chapter_number']}")
                logger.info(f"  - 是否启用优化: {result['optimization_enabled']}")
                logger.info(f"  - 翻译是否失败: {result['translation_failed']}")
                logger.info(f"  - 第一轮翻译长度: {len(result['first_translation'])} 字符")

                if result['translation_failed']:
                    logger.warning(f"  ❌ 翻译失败: {result.get('error_message', '未知错误')}")
                else:
                    if result.get("optimized_translation"):
                        logger.info(f"  - 优化翻译长度: {len(result['optimized_translation'])} 字符")
                    logger.info(f"  - 最终翻译长度: {len(result['final_translation'])} 字符")
                    logger.info(f"  ✅ 翻译成功")

                    # 显示翻译结果的前200个字符
                    logger.info(f"  - 最终翻译预览: {result['final_translation'][:200]}...")

            except Exception as e:
                logger.error(f"翻译第 {chapter.chapter_number} 章失败: {str(e)}")

        # 查询保存的翻译记录
        logger.info(f"\n{'=' * 50}")
        logger.info("检查数据库中保存的翻译记录")
        logger.info(f"{'=' * 50}")

        # 获取所有测试章节的翻译记录
        chapter_ids = [ch.id for ch in chapters]
        translations = await Translation.filter(chapter_id__in=chapter_ids, target_language="en").all()

        logger.info(f"找到 {len(translations)} 条翻译记录")

        for trans in translations:
            # 获取对应的章节信息
            chapter = await Chapter.get(id=trans.chapter_id)
            logger.info(f"  - 翻译ID: {trans.id}")
            logger.info(f"  - 章节: 第{chapter.chapter_number}章")
            logger.info(f"  - 目标语言: {trans.target_language}")
            logger.info(f"  - 状态: {trans.status}")
            logger.info(f"  - 使用模型: {trans.translation_model}")

            if trans.first_round_translation:
                logger.info(f"  - 第一轮翻译长度: {len(trans.first_round_translation)} 字符")
            if trans.optimized_translation:
                logger.info(f"  - 优化翻译长度: {len(trans.optimized_translation)} 字符")
            if trans.translated_text:
                logger.info(f"  - 最终翻译长度: {len(trans.translated_text)} 字符")
            logger.info("  ---")

        logger.info("\n🎉 中译英翻译器测试完成！")

    except Exception as e:
        logger.error(f"测试过程中发生错误: {str(e)}")
        raise


async def main():
    """主函数"""
    try:
        # 初始化数据库
        await setup_database()

        # 执行测试
        await test_translator()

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