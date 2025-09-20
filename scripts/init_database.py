#!/usr/bin/env python3
"""
数据库初始化脚本
使用 Tortoise ORM 创建数据表和初始数据
"""

import asyncio
import sys
import os

# 添加项目根目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import init_database, create_tables, close_database


async def init_db():
    """
    初始化数据库
    创建所有数据表
    """
    try:
        print("正在初始化数据库连接...")
        await init_database()

        print("正在创建数据表...")
        await create_tables()

        print("数据库初始化完成！")

    except Exception as e:
        print(f"数据库初始化失败: {e}")
        return False
    finally:
        print("正在关闭数据库连接...")
        await close_database()

    return True


async def main():
    """
    主函数
    """
    print("=" * 50)
    print("数据库初始化脚本")
    print("=" * 50)

    success = await init_db()

    if success:
        print("\n✅ 数据库初始化成功！")
        return 0
    else:
        print("\n❌ 数据库初始化失败！")
        return 1


if __name__ == "__main__":
    # 运行异步主函数
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
