"""
翻译模型
"""

from tortoise import fields
from .base import BaseModel


class Translation(BaseModel):
    """
    翻译表
    存储各语言的翻译结果和审核状态
    """

    # 主键字段 - 自增整数
    id = fields.IntField(pk=True, description="翻译ID")

    # 项目关联字段
    chapter = fields.ForeignKeyField("models.Chapter", related_name="translations", description="所属章节")

    # 目标语言
    target_language = fields.CharField(max_length=10, description="翻译目标语言代码")

    # 翻译内容字段
    first_round_translation = fields.TextField(null=True, description="第一轮翻译结果")
    optimized_translation = fields.TextField(null=True, description="第二轮优化结果")
    translated_text = fields.TextField(null=True, description="最终翻译结果（默认和optimized_translation一样）")

    # 翻译模型信息
    translation_model = fields.CharField(max_length=100, null=True, description="翻译使用的模型")

    # 审核状态
    status = fields.CharField(max_length=50, default="pending", description="审核状态")
    notes = fields.TextField(null=True, description="审核意见")

    class Meta:
        table = "translations"
        # 索引定义：大幅提升导出性能
        indexes = [
            # 单字段索引：按章节查询翻译
            ("chapter_id",),
            # 单字段索引：按目标语言查询
            ("target_language",),
            # 单字段索引：按状态查询
            ("status",),
            # 复合索引：导出最常用的查询组合（chapter_id + target_language + status）
            ("chapter_id", "target_language", "status"),
        ]
