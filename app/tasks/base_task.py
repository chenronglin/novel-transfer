"""
基础任务类
定义 Celery 任务的通用行为和状态管理
"""

from celery import Task
from typing import Any, Dict, Optional
import logging
import traceback
import asyncio

logger = logging.getLogger(__name__)


class BaseTask(Task):
    """
    基础任务类，提供通用的任务状态管理和错误处理

    重要：所有继承此类的任务都应该使用 @with_db_connection 装饰器，
    这样 update_progress 方法就可以复用主任务的数据库连接，避免频繁开关连接。
    """

    def __init__(self):
        self.task_id: Optional[str] = None
        self.db_task_id: Optional[int] = None
        self._db_initialized: bool = False  # 标记数据库连接是否已由外部初始化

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
        self._update_task_status("failed", error_message=error_msg, error_details=error_traceback)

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
        更新任务进度（同步方法）

        注意：此方法必须在已有数据库连接的上下文中调用（即在 @with_db_connection 装饰的任务内）
        不会创建新的连接和事件循环，直接使用现有的异步上下文

        Args:
            progress: 进度百分比 (0-100)
            status_message: 状态消息
        """
        logger.info(f"任务进度更新: {self.task_id}, 进度: {progress}%, 消息: {status_message}")

        # 检查是否在异步上下文中（即是否有运行的事件循环）
        try:
            asyncio.get_running_loop()
            # 在异步上下文中，创建一个任务来更新状态
            # 注意：不等待完成，避免阻塞主任务
            asyncio.create_task(self._async_update_task_status_reuse_connection("processing", progress, None, None, None, status_message))
        except RuntimeError:
            # 没有运行的事件循环，说明调用方式有误
            logger.warning("update_progress 在非异步上下文中调用，这可能导致性能问题。请确保任务使用了 @with_db_connection 装饰器。")
            # 降级方案：记录日志但不更新数据库
            return

        # 更新 Celery 任务状态
        self.update_state(state="PROGRESS", meta={"current": progress, "total": 100, "status": status_message})

    def _update_task_status(self, status: str, progress: Optional[int] = None, result: Optional[Dict] = None, error_message: Optional[str] = None, error_details: Optional[str] = None, status_message: Optional[str] = None) -> None:
        """
        更新数据库中的任务状态 - 用于生命周期回调（on_start, on_success, on_failure）

        此方法会创建独立的事件循环和数据库连接，因为生命周期回调在任务外部执行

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

        # 检查是否已有事件循环
        try:
            asyncio.get_running_loop()
            # 已有事件循环，复用连接
            logger.debug("检测到运行中的事件循环，复用数据库连接")
            # 注意：这里不能使用 asyncio.run()，会抛出异常
            # 应该让调用方在异步上下文中处理
            logger.warning("_update_task_status 在异步上下文中被调用，建议使用 update_progress 替代")
            return
        except RuntimeError:
            # 没有事件循环，创建新的（通常是生命周期回调）
            pass

        # 创建新的事件循环执行更新
        asyncio.run(self._async_update_task_status_with_new_connection(status, progress, result, error_message, error_details, status_message))

    async def _async_update_task_status_reuse_connection(self, status: str, progress: Optional[int], result: Optional[Dict], error_message: Optional[str], error_details: Optional[str], status_message: Optional[str]) -> None:
        """
        异步更新数据库任务状态（复用现有连接）

        此方法假设 Tortoise-ORM 已经初始化，不会创建新连接
        用于任务执行过程中的进度更新
        """
        try:
            from app.models import Task

            # 直接使用现有连接获取并更新任务记录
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

            # 保存到数据库（复用现有连接，不关闭）
            await db_task.save()

            logger.info(f"✅ 任务状态更新成功: ID={self.db_task_id}, {old_status} → {status}" + (f", 进度={progress}%" if progress is not None else ""))

        except Exception as e:
            logger.error(f"❌ 更新数据库任务状态失败: {str(e)}")

    async def _async_update_task_status_with_new_connection(self, status: str, progress: Optional[int], result: Optional[Dict], error_message: Optional[str], error_details: Optional[str], status_message: Optional[str]) -> None:
        """
        异步更新数据库任务状态（创建新连接）

        此方法用于生命周期回调（on_start, on_success, on_failure），
        这些回调在任务执行上下文外部，需要独立管理连接
        """
        from tortoise import Tortoise
        from app.config import settings

        # 初始化数据库连接
        await Tortoise.init(db_url=settings.database_url, modules={"models": ["app.models"]})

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

            logger.info(f"✅ 任务状态更新成功: ID={self.db_task_id}, {old_status} → {status}" + (f", 进度={progress}%" if progress is not None else ""))

        except Exception as e:
            logger.error(f"❌ 更新数据库任务状态失败: {str(e)}")
        finally:
            # 关闭数据库连接
            await Tortoise.close_connections()
            logger.debug("Tortoise-ORM shutdown (生命周期回调)")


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
        return {"worldview": None, "characters": [], "terminologies": [], "rules": []}
