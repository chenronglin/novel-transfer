from contextlib import asynccontextmanager
from fastapi import FastAPI
from tortoise import Tortoise
from tortoise.contrib.fastapi import register_tortoise

from app.config import settings


# Tortoise ORM 配置
TORTOISE_ORM = {
    "connections": {
        "default": settings.database_url,
    },
    "apps": {
        "models": {
            "models": ["app.models"],
            "default_connection": "default",
        },
    },
    "use_tz": True,
    "timezone": "Asia/Shanghai",
}


async def init_database():
    """
    初始化数据库连接
    """
    await Tortoise.init(config=TORTOISE_ORM)


async def close_database():
    """
    关闭数据库连接
    """
    await Tortoise.close_connections()


async def create_tables():
    """
    创建所有表
    """
    await Tortoise.generate_schemas()


async def drop_tables():
    """
    删除所有表
    """
    await Tortoise._drop_databases()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理：启动时初始化数据库，关闭时清理资源"""
    # 启动时初始化数据库
    await Tortoise.init(config=TORTOISE_ORM)
    yield
    # 应用关闭时清理数据库连接
    await Tortoise.close_connections()
