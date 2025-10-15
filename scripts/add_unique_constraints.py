#!/usr/bin/env python3
"""
数据库迁移脚本：为 Character 和 Terminology 表添加唯一约束和索引

运行方式：
    uv run scripts/add_unique_constraints.py
"""

import asyncio
import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from tortoise import Tortoise  # noqa: E402
from app.config import settings  # noqa: E402


async def add_unique_constraints():
    """添加唯一约束和索引到数据库"""

    # 初始化数据库连接
    await Tortoise.init(db_url=settings.database_url, modules={"models": ["app.models"]})

    # 获取数据库连接
    conn = Tortoise.get_connection("default")

    print("🔧 开始数据库迁移...")

    # 1. 为 characters 表添加唯一约束和索引
    print("\n📋 处理 characters 表...")

    # 检查是否已存在唯一约束
    try:
        # 先删除可能存在的重复数据（保留最早创建的记录）
        print("  检查并清理重复的角色记录...")
        await conn.execute_query("""
            DELETE c1 FROM characters c1
            INNER JOIN characters c2
            WHERE c1.id > c2.id
            AND c1.project_id = c2.project_id
            AND c1.name = c2.name
        """)

        # 添加唯一约束（如果不存在）
        print("  添加唯一约束: (project_id, name)...")
        await conn.execute_query("""
            ALTER TABLE characters
            ADD UNIQUE INDEX idx_characters_project_name (project_id, name)
        """)
        print("  ✅ characters 表唯一约束添加成功")
    except Exception as e:
        if "Duplicate key name" in str(e):
            print("  ℹ️  唯一约束已存在，跳过")
        else:
            print(f"  ❌ 添加唯一约束失败: {e}")

    # 添加普通索引（如果需要）
    try:
        print("  添加索引: project_id...")
        await conn.execute_query("""
            ALTER TABLE characters
            ADD INDEX idx_characters_project (project_id)
        """)
        print("  ✅ characters 表索引添加成功")
    except Exception as e:
        if "Duplicate key name" in str(e):
            print("  ℹ️  索引已存在，跳过")
        else:
            print(f"  ⚠️  添加索引失败（可忽略）: {e}")

    # 2. 为 terminologies 表添加唯一约束和索引
    print("\n📋 处理 terminologies 表...")

    try:
        # 先删除可能存在的重复数据
        print("  检查并清理重复的术语记录...")
        await conn.execute_query("""
            DELETE t1 FROM terminologies t1
            INNER JOIN terminologies t2
            WHERE t1.id > t2.id
            AND t1.project_id = t2.project_id
            AND t1.term = t2.term
        """)

        # 添加唯一约束
        print("  添加唯一约束: (project_id, term)...")
        await conn.execute_query("""
            ALTER TABLE terminologies
            ADD UNIQUE INDEX idx_terminologies_project_term (project_id, term)
        """)
        print("  ✅ terminologies 表唯一约束添加成功")
    except Exception as e:
        if "Duplicate key name" in str(e):
            print("  ℹ️  唯一约束已存在，跳过")
        else:
            print(f"  ❌ 添加唯一约束失败: {e}")

    # 添加普通索引
    try:
        print("  添加索引: project_id...")
        await conn.execute_query("""
            ALTER TABLE terminologies
            ADD INDEX idx_terminologies_project (project_id)
        """)
        print("  ✅ terminologies 表索引添加成功")
    except Exception as e:
        if "Duplicate key name" in str(e):
            print("  ℹ️  索引已存在，跳过")
        else:
            print(f"  ⚠️  添加索引失败（可忽略）: {e}")

    print("\n✨ 数据库迁移完成！")
    print("\n📊 统计信息:")

    # 统计表信息
    result = await conn.execute_query("SELECT COUNT(*) as count FROM characters")
    char_count = result[1][0]["count"]
    print(f"  - characters 表记录数: {char_count}")

    result = await conn.execute_query("SELECT COUNT(*) as count FROM terminologies")
    term_count = result[1][0]["count"]
    print(f"  - terminologies 表记录数: {term_count}")

    # 关闭数据库连接
    await Tortoise.close_connections()
    print("\n👋 数据库连接已关闭")


if __name__ == "__main__":
    print("=" * 60)
    print("数据库迁移脚本：添加唯一约束和索引")
    print("=" * 60)

    try:
        asyncio.run(add_unique_constraints())
    except KeyboardInterrupt:
        print("\n⚠️  用户中断迁移")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ 迁移失败: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)
