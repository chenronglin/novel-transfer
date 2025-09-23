"""
Celery 应用配置文件
配置 Celery 实例和任务队列
"""

from celery import Celery
from app.config import settings

# 兼容旧版核心函数命名，确保任务模块可正常导入
import app.core.worldview_extraction as _worldview_module

if not hasattr(_worldview_module, "worldview_extraction_core"):
    _worldview_module.worldview_extraction_core = (
        _worldview_module.extract_worldview_core
    )

# 创建 Celery 应用实例
celery_app = Celery(
    "noveltransfer",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=[
        "app.tasks.novel_tasks",  # 包含任务模块
    ],
)

# Celery 配置
celery_app.conf.update(
    # 任务序列化格式
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Shanghai",
    enable_utc=False,
    # 任务路由配置 - 将不同类型的任务分配到不同队列
    task_routes={
        "app.tasks.novel_tasks.process_novel_document": {
            "queue": "document_processing"
        },
        "app.tasks.novel_tasks.extract_worldview": {"queue": "knowledge_extraction"},
        "app.tasks.novel_tasks.extract_chapters": {"queue": "knowledge_extraction"},
        "app.tasks.novel_tasks.translate_chapter_to_english": {"queue": "translation"},
        "app.tasks.novel_tasks.translate_chapter_to_multilingual": {
            "queue": "translation"
        },
        "app.tasks.novel_tasks.export_translations_to_word": {
            "queue": "postprocessing"
        },
    },
    # 队列定义
    task_default_queue="default",
    task_default_exchange="default",
    task_default_exchange_type="direct",
    task_default_routing_key="default",
    # 工作者配置
    worker_prefetch_multiplier=1,  # 每个工作者一次只处理一个任务
    task_acks_late=True,  # 任务完成后再确认
    worker_disable_rate_limits=False,
    # 结果过期时间（秒）
    result_expires=36000,
    # 任务超时配置
    task_soft_time_limit=18000,  # 软超时 300 分钟
    task_time_limit=36000,  # 硬超时 600 分钟
)

# 定义队列
from kombu import Queue

celery_app.conf.task_queues = (
    Queue("default"),
    Queue("document_processing"),
    Queue("knowledge_extraction"),
    Queue("translation"),
    Queue("postprocessing"),
)

# 自动发现任务
celery_app.autodiscover_tasks()
