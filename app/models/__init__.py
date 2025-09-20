# -*- coding: utf-8 -*-
"""
数据模型模块
包含所有数据库模型定义
"""

# 导入所有模型，确保Tortoise ORM能够发现它们
from .base import BaseModel
from .project import Project
from .chapter import Chapter
from .character import Character
from .terminology import Terminology
from .rule import Rule
from .prompt import Prompt
from .task import Task
from .translation import Translation

# 导出所有模型
__all__ = [
    "BaseModel",
    "Project",
    "Chapter",
    "Character",
    "Terminology",
    "Rule",
    "Prompt",
    "Task",
    "Translation",
]