# app/config.py
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # 数据库配置
    database_url: str = "mysql://root:devrootpass@localhost:3306/aiend"

    # Redis配置
    redis_url: str = "redis://localhost:6379/0"

    # AI模型配置
    openai_api_key: str = ""
    openai_base_url: str = "https://openrouter.ai/api/v1"
    openai_model: str = "gpt-5-mini"
    openai_max_tokens: int = 65535
    openai_temperature: float = 0.7
    openai_rate_limit_delay: float = 1.0

    # 文件存储配置
    upload_path: str = "storage/uploads"
    cache_path: str = "storage/caches"
    log_path: str = "storage/logs"
    ruoyi_upload_path: str = "/Users/moses/Developer/ruoyi-file-server/upload"  # 若依文件服务器上传路径
    max_file_size: int = 104857600  # 100MB

    # Celery配置
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/1"

    # API配置
    api_host: str = "127.0.0.1"
    api_port: int = 8000

    project_name: str = "NovelTransfer"
    version: str = "1.0.0"

    # 日志配置
    log_level: str = "INFO"

    class Config:
        env_file = ".env"


settings = Settings()
