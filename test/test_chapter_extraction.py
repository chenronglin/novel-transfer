#!/usr/bin/env python3
"""
章节提取测试脚本
测试 app.core.chapter_extraction.chapter_extraction_core 函数
"""

import asyncio
import sys
import os

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import init_database, close_database
from app.core.chapter_extraction import chapter_extraction_core


async def progress_callback(progress: float, message: str):
    """
    进度回调函数，用于显示提取进度
    """
    print(f"[{progress:5.1f}%] {message}")


async def test_chapter_extraction():
    """
    测试章节提取功能
    """
    project_id = "7fde9d49-6971-4172-80f6-be2bc5d61ef4"
    limit_chapters = 3  # 测试前三章

    print("=" * 60)
    print("章节提取测试脚本")
    print("=" * 60)
    print(f"测试项目ID: {project_id}")
    print(f"限制处理章节数: {limit_chapters}")
    print()

    try:
        # 初始化数据库连接
        print("📋 正在初始化数据库连接...")
        await init_database()
        print("✅ 数据库连接成功")
        print()

        # 验证项目存在且有章节数据
        from app.models.chapter import Chapter

        chapters = await Chapter.filter(project_id=project_id).order_by("chapter_number").limit(limit_chapters).all()

        if not chapters:
            print(f"❌ 项目 {project_id} 没有找到章节数据")
            return False

        print(f"✅ 项目验证成功，找到 {len(chapters)} 个章节可供测试")
        for chapter in chapters:
            print(f"   - 第{chapter.chapter_number}章: {chapter.title}")
        print()

        # 执行章节提取
        print("📖 开始执行章节提取...")
        print("-" * 40)

        result = await chapter_extraction_core(
            project_id=project_id,
            limit_chapters=limit_chapters,
            ai_model="gpt-5-mini",
            temperature=0.3,
            force_re_extract=False,  # 是否强制重新提取以便测试
            cache_enabled=True,
            progress_callback=progress_callback,
        )

        print("-" * 40)
        print("✅ 章节提取完成！")
        print()

        # 显示提取结果
        print("📊 提取结果:")
        print(f"  项目ID: {result['project_id']}")
        print(f"  处理章节数: {result['processed_chapters']}")
        print(f"  提取角色数: {result['extracted_characters']}")
        print(f"  提取术语数: {result['extracted_terminologies']}")
        print(f"  任务类型: {result['task_type']}")
        print(f"  状态: {result['status']}")
        print()

        # 显示处理的章节
        if result.get("chapters_updated"):
            print("📖 处理的章节:")
            for chapter_num in result["chapters_updated"]:
                print(f"  - 第{chapter_num}章")
            print()

        # 显示保存的角色
        if result.get("characters_saved"):
            print("👥 保存的角色:")
            characters = result["characters_saved"]
            for i, char in enumerate(characters[:10]):  # 最多显示10个
                print(f"  {i + 1}. {char}")
            if len(characters) > 10:
                print(f"  ... 还有 {len(characters) - 10} 个角色")
            print()

        # 显示保存的术语
        if result.get("terminologies_saved"):
            print("📚 保存的术语:")
            terminologies = result["terminologies_saved"]
            for i, term in enumerate(terminologies[:10]):  # 最多显示10个
                print(f"  {i + 1}. {term}")
            if len(terminologies) > 10:
                print(f"  ... 还有 {len(terminologies) - 10} 个术语")
            print()

        # 验证数据库中的数据
        print("🔍 验证数据库中的数据...")

        from app.models.character import Character
        from app.models.terminology import Terminology

        # 检查角色数据
        db_characters = await Character.filter(project_id=project_id).all()
        print(f"  数据库中的角色总数: {len(db_characters)}")

        # 检查术语数据
        db_terminologies = await Terminology.filter(project_id=project_id).all()
        print(f"  数据库中的术语总数: {len(db_terminologies)}")

        # 检查章节摘要更新
        updated_chapters = await Chapter.filter(project_id=project_id, chapter_number__in=result["chapters_updated"]).all()

        chapters_with_summary = sum(1 for ch in updated_chapters if ch.summary)
        print(f"  有摘要的章节数: {chapters_with_summary}/{len(updated_chapters)}")

        print()
        print("🎉 测试成功完成！")

        return True

    except ValueError as e:
        print(f"❌ 业务逻辑错误: {e}")
        print()
        print("💡 可能的原因:")
        print("  - 项目ID不存在")
        print("  - 项目没有章节数据")
        print("  - 提示词模板未正确配置")
        print("  - AI服务配置问题")
        return False

    except Exception as e:
        print(f"❌ 系统错误: {e}")
        print(f"错误类型: {type(e).__name__}")
        import traceback

        print("\n📋 详细错误信息:")
        traceback.print_exc()
        return False

    finally:
        # 关闭数据库连接
        print("\n🔒 正在关闭数据库连接...")
        await close_database()
        print("✅ 数据库连接已关闭")


async def main():
    """
    主测试函数
    """
    success = await test_chapter_extraction()

    if success:
        print("\n" + "=" * 60)
        print("✅ 所有测试通过！")
        print("=" * 60)
        return 0
    else:
        print("\n" + "=" * 60)
        print("❌ 测试失败！")
        print("=" * 60)
        return 1


if __name__ == "__main__":
    # 运行测试
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
