"""
规则模型
"""

from tortoise import fields
from .base import BaseModel


class Rule(BaseModel):
    """
    规则表 (1对多关系)
    存储翻译规则，与项目建立1对多关系
    注：翻译规则由外部输入并保存在系统内
    """

    # 主键字段 - 自增整数
    id = fields.IntField(pk=True, description="规则ID")

    # 项目关联字段
    project = fields.ForeignKeyField("models.Project", related_name="rules", description="所属项目")

    # 规则基本信息
    name = fields.CharField(max_length=200, description="规则名称")
    translation = fields.CharField(max_length=200, null=True, description="英文翻译")
    description = fields.TextField(null=True, description="规则描述")

    class Meta:
        table = "rules"
