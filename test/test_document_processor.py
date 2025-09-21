#!/usr/bin/env python3
"""
文档处理器测试脚本
测试 app.core.document_processor.process_document 函数
"""

import asyncio
import sys
import os

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import init_database, close_database
from app.core.document_processor import process_document


async def test_process_document():
    """
    测试文档处理功能
    """
    project_id = "70a60b35-862d-49aa-b979-c6e649841ec1"
    # project_id = "da221921-78c9-4d19-a061-a8d5ff2cb550"

    print("=" * 60)
    print("文档处理器测试脚本")
    print("=" * 60)
    print(f"测试项目ID: {project_id}")
    print()

    try:
        # 初始化数据库连接
        print("📋 正在初始化数据库连接...")
        await init_database()
        print("✅ 数据库连接成功")
        print()

        # 执行文档处理
        print("📝 开始执行文档处理...")
        print("-" * 40)

        result = await process_document(project_id)

        print("-" * 40)
        print("✅ 文档处理完成！")
        print()

        # 显示处理结果
        print("📊 处理结果:")
        print(f"  项目ID: {result['project_id']}")
        print(f"  检测到章节数: {result['chapters_detected']}")
        print(f"  总字数: {result['total_words']:,}")
        print(f"  平均章节长度: {result['average_chapter_length']:,} 字")
        print()

        print("🔄 已完成的处理步骤:")
        for i, step in enumerate(result["processing_steps_completed"], 1):
            step_names = {
                "project_validation": "项目验证",
                "content_reading": "内容读取",
                "content_cleaning": "内容清理",
                "chapter_splitting": "章节切分",
                "database_storage": "数据库存储",
                "stats_calculation": "统计计算",
            }
            step_name = step_names.get(step, step)
            print(f"  {i}. {step_name}")

        print()
        print("🎉 测试成功完成！")

        return True

    except ValueError as e:
        print(f"❌ 业务逻辑错误: {e}")
        print()
        print("💡 可能的原因:")
        print("  - 项目ID不存在")
        print("  - 项目未上传文档文件")
        print("  - 文档文件不存在或损坏")
        print("  - 文档内容格式问题")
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
    success = await test_process_document()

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
