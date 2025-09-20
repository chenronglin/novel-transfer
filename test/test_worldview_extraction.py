#!/usr/bin/env python3
"""
世界观提取测试脚本
测试 app.core.worldview_extraction.extract_worldview_core 函数
"""

import asyncio
import sys
import os

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import init_database, close_database
from app.core.worldview_extraction import extract_worldview_core


async def progress_callback(progress: float, message: str):
    """
    进度回调函数，用于显示提取进度
    """
    print(f"[{progress:5.1f}%] {message}")


async def test_worldview_extraction():
    """
    测试世界观提取功能
    """
    project_id = "a2632969-0650-4e48-ab64-4168e7f0f4bd"

    print("=" * 60)
    print("世界观提取测试脚本")
    print("=" * 60)
    print(f"测试项目ID: {project_id}")
    print()

    try:
        # 初始化数据库连接
        print("📋 正在初始化数据库连接...")
        await init_database()
        print("✅ 数据库连接成功")
        print()

        # 执行世界观提取
        print("🌍 开始执行世界观提取...")
        print("-" * 40)

        result = await extract_worldview_core(
            project_id=project_id,
            ai_model="gpt-5-mini",
            temperature=0.3,
            force_re_extract=True,  # 强制重新提取以便测试
            cache_enabled=True,
            progress_callback=progress_callback,
        )

        print("-" * 40)
        print("✅ 世界观提取完成！")
        print()

        # 显示提取结果
        print("📊 提取结果:")
        print(f"  项目ID: {result['project_id']}")
        print(f"  任务类型: {result['task_type']}")
        print(f"  状态: {result['status']}")
        print(f"  项目已更新: {result['updated_project']}")
        print()

        # 显示提取的世界观数据
        extraction_data = result.get("extraction_data", {})
        if extraction_data:
            print("🌍 世界观信息:")

            # 定义字段显示名称映射
            field_names = {"background": "世界背景", "magic_system": "魔法体系", "world_rules": "世界规则", "geography": "地理环境", "culture": "文化背景", "technology_level": "科技水平"}

            for key, value in extraction_data.items():
                field_name = field_names.get(key, key)
                if value and value.strip():
                    # 限制显示长度，避免输出过长
                    display_value = value[:200] + "..." if len(value) > 200 else value
                    print(f"  {field_name}: {display_value}")
                else:
                    print(f"  {field_name}: (暂未明确)")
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
    success = await test_worldview_extraction()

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
