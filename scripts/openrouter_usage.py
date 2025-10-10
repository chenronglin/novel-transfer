import sys
import asyncio
import requests
from datetime import datetime
from tortoise import Tortoise

from pathlib import Path

# 获取项目根目录
PROJECT_ROOT = Path(__file__).parent.parent
VENV_PATH = PROJECT_ROOT / ".venv"
VENV_PYTHON = VENV_PATH / "bin" / "python"
VENV_ACTIVATE = VENV_PATH / "bin" / "activate"
PID_FILE = PROJECT_ROOT / "celery_worker.pid"

# 添加项目路径到Python路径
sys.path.insert(0, str(PROJECT_ROOT))

from app.models.usage import Usage
from app.config import settings


async def init_db():
    """初始化数据库连接"""
    await Tortoise.init(
        db_url=settings.database_url,
        modules={"models": ["app.models.usage"]},
    )
    await Tortoise.generate_schemas()


async def save_usage_data(data_list):
    """
    保存使用量数据到数据库

    Args:
        data_list: 从 API 返回的数据列表
    """
    for item in data_list:
        # 解析日期字符串为 datetime 对象
        date_obj = datetime.strptime(item["date"], "%Y-%m-%d %H:%M:%S")

        # 创建或更新 Usage 记录
        await Usage.create(
            date=date_obj,
            model_permaslug=item["model_permaslug"],
            endpoint_id=item["endpoint_id"],
            usage=item["usage"],
            byok_usage_inference=item["byok_usage_inference"],
            requests=item["requests"],
            prompt_tokens=item["prompt_tokens"],
            completion_tokens=item["completion_tokens"],
            reasoning_tokens=item["reasoning_tokens"],
            model=item["model"],
            provider_name=item["provider_name"],
        )
        print(f"已保存: {item['model']} - {item['date']}")


async def main():
    """主函数：获取数据并保存到数据库"""
    # 初始化数据库连接
    await init_db()

    try:
        # 获取 OpenRouter 活动数据
        response = requests.get(
            "https://openrouter.ai/api/v1/activity",
            headers={"Authorization": "Bearer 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"},
        )

        # 解析响应数据
        result = response.json()
        print(f"获取到 {len(result['data'])} 条记录")

        # 保存数据到数据库
        await save_usage_data(result["data"])

        print("数据保存完成！")

    finally:
        # 关闭数据库连接
        await Tortoise.close_connections()


if __name__ == "__main__":
    # 运行异步主函数
    asyncio.run(main())
