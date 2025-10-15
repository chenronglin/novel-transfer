"""
术语模型
"""

from tortoise import fields
from .base import BaseModel


class Terminology(BaseModel):
    """
    术语表 (1对多关系)
    存储专有名词及其翻译，与项目建立1对多关系
    """

    # 主键字段 - 自增整数
    id = fields.IntField(pk=True, description="术语ID")

    # 项目关联字段
    project = fields.ForeignKeyField("models.Project", related_name="terminologies", description="所属项目")

    # 术语基本信息
    term = fields.CharField(max_length=200, description="术语原文")
    translation = fields.CharField(max_length=200, null=True, description="英文翻译")
    description = fields.TextField(null=True, description="术语描述/释义")

    # 其他字段
    notes = fields.TextField(null=True, description="备注信息")

    class Meta:
        table = "terminologies"
        # 唯一约束：同一项目中术语不能重复
        unique_together = (("project_id", "term"),)
        # 索引定义：提升查询性能
        indexes = [
            # 单字段索引：按项目查询术语
            ("project_id",),
            # 复合索引：按项目和术语查询（用于查重）
            ("project_id", "term"),
        ]
