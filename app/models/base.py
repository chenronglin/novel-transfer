"""
基础模型类
提供所有模型的公共字段和方法
"""

from tortoise.models import Model
from tortoise import fields
from typing import Optional
from datetime import datetime


class BaseModel(Model):
    """
    基础模型类，提供所有模型的公共字段
    包含通用的创建时间、更新时间等字段
    """

    # 公共时间字段
    created_at = fields.DatetimeField(auto_now_add=True, description="创建时间")
    updated_at = fields.DatetimeField(auto_now=True, description="更新时间")

    class Meta:
        # 设置为抽象模型，不会在数据库中创建对应的表
        abstract = True

    def __str__(self) -> str:
        """返回模型的字符串表示"""
        return f"<{self.__class__.__name__}({self.pk})>"

    def to_dict(self, exclude_fields: Optional[list] = None) -> dict:
        """
        将模型转换为字典格式

        Args:
            exclude_fields: 需要排除的字段列表

        Returns:
            dict: 模型的字典表示
        """
        exclude_fields = exclude_fields or []
        result = {}

        for field_name in self._meta.fields:
            if field_name not in exclude_fields:
                value = getattr(self, field_name, None)
                # 处理日期时间字段的序列化
                if isinstance(value, datetime):
                    result[field_name] = value.isoformat()
                else:
                    result[field_name] = value

        return result
