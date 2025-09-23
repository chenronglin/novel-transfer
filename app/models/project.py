"""
项目模型
"""

from pathlib import Path
from typing import Optional
from urllib.parse import unquote

from tortoise import fields

from app.config import settings

from .base import BaseModel
from .chapter import Chapter
from .character import Character
from .rule import Rule
from .task import Task
from .terminology import Terminology


class Project(BaseModel):
    """
    项目表
    存储翻译项目的基本信息、状态和文档信息
    """

    # 主键字段 - 使用VARCHAR(50)存储UUID字符串
    id = fields.CharField(max_length=50, pk=True, description="项目ID (UUID)")

    # 基本信息字段
    name = fields.CharField(max_length=200, description="项目名称")
    author = fields.CharField(max_length=100, null=True, description="作者")
    genre = fields.CharField(max_length=100, description="小说类型（狼人文、霸总文、黑帮文 等）")
    description = fields.TextField(null=True, description="项目描述")

    # 状态字段
    status = fields.CharField(max_length=50, description="项目状态")

    # 语言相关字段
    source_language = fields.CharField(max_length=10, default="zh", description="源语言")
    target_languages = fields.JSONField(description="目标语言列表")

    # 文档相关字段
    document_file = fields.CharField(max_length=500, null=True, description="文档文件位置")
    word_count = fields.IntField(null=True, description="文档总字数")
    chapter_count = fields.IntField(null=True, description="章节总数")

    # 其他字段
    world_views = fields.JSONField(null=True, description="小说世界观")
    notes = fields.TextField(null=True, description="备注信息")

    # 关联关系
    # 一对多关系
    chapters: fields.ReverseRelation["Chapter"]
    characters: fields.ReverseRelation["Character"]
    terminologies: fields.ReverseRelation["Terminology"]
    rules: fields.ReverseRelation["Rule"]
    tasks: fields.ReverseRelation["Task"]

    class Meta:
        table = "projects"

    @property
    def document_file_absolute_path(self) -> Optional[Path]:
        """将数据库中的相对路径转换为绝对路径"""
        if not self.document_file:
            return None

        # 数据库里可能保存了 URL 编码的路径，这里先解码避免中文字符丢失
        raw_path = unquote(self.document_file.strip())
        if not raw_path:
            return None

        prefix = "/profile"
        if raw_path.startswith(prefix):
            suffix = raw_path[len(prefix) :].lstrip("/")
            if not suffix:
                return Path(settings.ruoyi_upload_path)
            return Path(settings.ruoyi_upload_path) / suffix

        return Path(raw_path)
