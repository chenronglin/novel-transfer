"""
任务模型
"""

from tortoise import fields
from .base import BaseModel


class Task(BaseModel):
    """
    任务表
    记录各类异步任务的执行情况
    """

    # 主键字段 - 自增整数
    id = fields.IntField(pk=True, description="任务ID")

    # 项目关联字段
    project = fields.ForeignKeyField("models.Project", related_name="tasks", description="关联项目")

    # 任务基本信息
    task_type = fields.CharField(max_length=50, description="任务类型")

    # 任务状态
    status = fields.CharField(max_length=50, description="任务状态")

    # 任务进度 (0-100)
    progress = fields.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0.00,
        description="任务进度 (0.00-100.00)",
    )

    # 任务元数据 - 存储任务相关的额外信息
    metadata = fields.JSONField(null=True, description="任务元数据")

    class Meta:
        table = "tasks"

    async def update_progress(self, progress: float, metadata: dict = None):
        """更新任务进度（计算字段）"""
        if 0.0 <= progress <= 100.0:
            self.progress = progress
            if metadata:
                self.metadata = {**(self.metadata or {}), **metadata}
            await self.save()
        else:
            raise ValueError("Progress must be between 0.0 and 100.0")

    async def complete_task(self, result_data: dict = None):
        """完成任务（计算字段）"""
        self.status = "completed"
        self.progress = 100.0
        if result_data and self.metadata:
            self.metadata.update(result_data)
        elif result_data:
            self.metadata = result_data
        await self.save()

    async def fail_task(self, error_message: str):
        """任务失败（计算字段）"""
        self.status = "failed"
        if not self.metadata:
            self.metadata = {}
        self.metadata["error_message"] = error_message
        await self.save()

    def is_finished(self) -> bool:
        """检查任务是否已结束（计算字段）"""
        return self.status in ["completed", "failed"]
