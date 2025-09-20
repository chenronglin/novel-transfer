"""
基础任务类
定义 Celery 任务的通用行为和状态管理
"""

from celery import Task
from typing import Any, Dict, Optional
import logging
import traceback
import asyncio
import threading

logger = logging.getLogger(__name__)


class BaseTask(Task):
    """
    基础任务类，提供通用的任务状态管理和错误处理
    """

    def __init__(self):
        self.task_id: Optional[str] = None
        self.db_task_id: Optional[int] = None

    def on_start(self, task_id: str, args: tuple, kwargs: dict) -> None:
        """
        任务开始时的回调
        更新数据库中的任务状态为 processing
        """
        self.task_id = task_id
        if args and len(args) > 0:
            self.db_task_id = args[0]  # 第一个参数通常是数据库任务ID

        logger.info(f"任务开始执行: {task_id}, 数据库任务ID: {self.db_task_id}")

        # 更新数据库任务状态
        self._update_task_status("processing", progress=0)

    def on_success(self, retval: Any, task_id: str, args: tuple, kwargs: dict) -> None:
        """
        任务成功完成时的回调
        更新数据库中的任务状态为 completed
        """
        logger.info(f"任务成功完成: {task_id}")

        # 更新数据库任务状态
        self._update_task_status("completed", progress=100, result=retval)

    def on_failure(self, exc: Exception, task_id: str, args: tuple, kwargs: dict, einfo) -> None:
        """
        任务失败时的回调
        更新数据库中的任务状态为 failed
        """
        error_msg = str(exc)
        error_traceback = traceback.format_exc()

        logger.error(f"任务执行失败: {task_id}, 错误: {error_msg}")
        logger.error(f"错误堆栈: {error_traceback}")

        # 更新数据库任务状态
        self._update_task_status(
            "failed",
            error_message=error_msg,
            error_details=error_traceback
        )

    def on_retry(self, exc: Exception, task_id: str, args: tuple, kwargs: dict, einfo) -> None:
        """
        任务重试时的回调
        更新数据库中的任务状态为 retrying
        """
        logger.warning(f"任务重试: {task_id}, 错误: {str(exc)}")

        # 更新数据库任务状态
        self._update_task_status("retrying", error_message=str(exc))

    def update_progress(self, progress: int, status_message: str = "") -> None:
        """
        更新任务进度

        Args:
            progress: 进度百分比 (0-100)
            status_message: 状态消息
        """
        logger.info(f"任务进度更新: {self.task_id}, 进度: {progress}%, 消息: {status_message}")

        # 更新数据库中的任务状态和进度
        self._update_task_status("processing", progress=progress, status_message=status_message)

        # 更新 Celery 任务状态
        self.update_state(
            state='PROGRESS',
            meta={'current': progress, 'total': 100, 'status': status_message}
        )

    def _update_task_status(
        self,
        status: str,
        progress: Optional[int] = None,
        result: Optional[Dict] = None,
        error_message: Optional[str] = None,
        error_details: Optional[str] = None,
        status_message: Optional[str] = None
    ) -> None:
        """
        更新数据库中的任务状态 - 唯一的状态更新方法

        Args:
            status: 任务状态
            progress: 进度百分比
            result: 任务结果
            error_message: 错误消息
            error_details: 错误详情
            status_message: 状态消息
        """
        if not self.db_task_id:
            logger.warning("数据库任务ID为空，跳过状态更新")
            return

        def update_in_thread():
            """在独立线程中执行数据库更新"""
            asyncio.run(self._async_update_task_status(
                status, progress, result, error_message, error_details, status_message
            ))

        # 在新线程中执行数据库更新，避免阻塞主任务
        thread = threading.Thread(target=update_in_thread, daemon=True)
        thread.start()
        thread.join(timeout=10)  # 最多等待10秒

        if thread.is_alive():
            logger.error(f"数据库状态更新超时: Task ID={self.db_task_id}")

    async def _async_update_task_status(
        self, status: str, progress: Optional[int], result: Optional[Dict],
        error_message: Optional[str], error_details: Optional[str], status_message: Optional[str]
    ) -> None:
        """
        异步更新数据库任务状态
        """
        from tortoise import Tortoise
        from app.config import settings

        # 初始化数据库连接
        await Tortoise.init(
            db_url=settings.database_url,
            modules={"models": ["app.models"]}
        )

        try:
            from app.models import Task

            # 获取并更新任务记录
            db_task = await Task.get(id=self.db_task_id)
            old_status = db_task.status

            # 更新状态
            db_task.status = status

            # 更新进度
            if progress is not None:
                db_task.progress = progress

            # 更新错误消息
            if error_message:
                db_task.error_message = error_message

            # 更新元数据
            if not db_task.metadata:
                db_task.metadata = {}

            if result:
                db_task.metadata["result"] = result

            if error_details:
                db_task.metadata["error_details"] = error_details

            if status_message:
                db_task.metadata["progress_message"] = status_message

            # 保存到数据库
            await db_task.save()

            logger.info(
                f"✅ 任务状态更新成功: ID={self.db_task_id}, {old_status} → {status}"
                + (f", 进度={progress}%" if progress is not None else "")
            )

        except Exception as e:
            logger.error(f"❌ 更新数据库任务状态失败: {str(e)}")
        finally:
            # 关闭数据库连接
            await Tortoise.close_connections()


class NovelProcessingTask(BaseTask):
    """
    小说处理专用的基础任务类
    提供小说相关的通用功能
    """

    def validate_project_exists(self, project_id: int) -> bool:
        """
        验证项目是否存在

        Args:
            project_id: 项目ID

        Returns:
            bool: 项目是否存在
        """
        # TODO: 实现项目存在性验证
        logger.info(f"验证项目存在性: {project_id}")
        return True

    def validate_chapter_exists(self, chapter_id: int) -> bool:
        """
        验证章节是否存在

        Args:
            chapter_id: 章节ID

        Returns:
            bool: 章节是否存在
        """
        # TODO: 实现章节存在性验证
        logger.info(f"验证章节存在性: {chapter_id}")
        return True

    def get_project_knowledge(self, project_id: int) -> Dict:
        """
        获取项目的知识库信息

        Args:
            project_id: 项目ID

        Returns:
            Dict: 包含世界观、角色、术语等信息的字典
        """
        # TODO: 从数据库获取项目知识库
        logger.info(f"获取项目知识库: {project_id}")
        return {
            "worldview": None,
            "characters": [],
            "terminologies": [],
            "rules": []
        }