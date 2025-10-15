"""
角色模型
"""

from tortoise import fields
from .base import BaseModel


class Character(BaseModel):
    """
    角色表 (1对多关系)
    存储角色信息，与项目建立1对多关系
    """

    # 主键字段 - 自增整数
    id = fields.IntField(pk=True, description="角色ID")

    # 项目关联字段
    project = fields.ForeignKeyField("models.Project", related_name="characters", description="所属项目")

    # 角色基本信息
    name = fields.CharField(max_length=200, description="角色姓名")
    translation = fields.CharField(max_length=200, null=True, description="英文翻译")

    # 首次出现章节
    first_appearance_chapter = fields.IntField(null=True, description="首次出现章节")

    # 其他字段
    notes = fields.TextField(null=True, description="备注信息")

    class Meta:
        table = "characters"
        # 唯一约束：同一项目中角色名称不能重复
        unique_together = (("project_id", "name"),)
        # 索引定义：提升查询性能
        indexes = [
            # 单字段索引：按项目查询角色
            ("project_id",),
            # 复合索引：按项目和名称查询（用于查重）
            ("project_id", "name"),
        ]
