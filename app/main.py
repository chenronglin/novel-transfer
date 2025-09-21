"""
主应用模块
FastAPI应用创建和配置
"""

import requests
from app.config import settings
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import api_router
from app.database import lifespan


def create_app() -> FastAPI:
    """创建FastAPI应用实例"""
    app = FastAPI(
        title="小说翻译系统API",
        description="AI驱动的小说多语言翻译系统",
        version="1.0.0",
        lifespan=lifespan,  # 使用生命周期管理
    )

    # CORS中间件配置
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # 生产环境中应该配置具体的域名
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 注册API路由
    app.include_router(api_router)

    return app


# 创建应用实例
app = create_app()


@app.get("/")
async def root():
    """根路径健康检查"""
    return {"message": "小说翻译系统API", "version": "1.0.0", "status": "运行中"}


@app.get("/health")
async def health_check():
    """健康检查接口"""
    return {"status": "healthy", "database": "connected"}


@app.get("/credits")
async def credits_check():
    """token余额接口"""
    response = requests.get(
        "https://openrouter.ai/api/v1/credits",
        headers={"Authorization": f"Bearer {settings.openai_api_key}"},
    )
    data = response.json().get("data", {})
    return {
        "credits": round(
            float(data.get("total_credits", 0)) - float(data.get("total_usage", 0)), 2
        )
    }
