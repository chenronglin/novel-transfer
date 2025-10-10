from tortoise import fields
from app.models.base import BaseModel


class Usage(BaseModel):
    """
    模型使用统计信息表
    记录 AI 模型的使用情况，包括请求次数、token 消耗等
    """

    # 主键由 BaseModel 提供的 id 字段

    # 日期时间
    date = fields.DatetimeField(description="日期时间")

    # 模型永久标识
    model_permaslug = fields.CharField(max_length=255, description="模型永久标识")

    # 端点ID（UUID格式）
    endpoint_id = fields.CharField(max_length=36, description="端点ID（UUID格式）")

    # 使用量（使用 DecimalField 存储精确的小数值）
    usage = fields.DecimalField(max_digits=10, decimal_places=6, description="使用量")

    # BYOK推理使用量
    byok_usage_inference = fields.IntField(default=0, description="BYOK推理使用量")

    # 请求次数
    requests = fields.IntField(default=0, description="请求次数")

    # 提示词 tokens 数量
    prompt_tokens = fields.IntField(default=0, description="提示词 tokens 数量")

    # 完成 tokens 数量
    completion_tokens = fields.IntField(default=0, description="完成 tokens 数量")

    # 推理 tokens 数量
    reasoning_tokens = fields.IntField(default=0, description="推理 tokens 数量")

    # 模型名称
    model = fields.CharField(max_length=255, description="模型名称")

    # 提供商名称
    provider_name = fields.CharField(max_length=100, description="提供商名称")

    class Meta:
        table = "usages"
        # 添加索引以提升查询性能
        indexes = [
            ("date",),
            ("model",),
            ("provider_name",),
            ("endpoint_id",),
        ]

    def __str__(self):
        return f"Usage({self.model} - {self.date})"
