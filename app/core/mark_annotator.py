"""
标注文本中的角色和术语模块
功能：
1. 从数据库读取角色信息（包括别名）
2. 从数据库读取术语信息
3. 将标注替换为对应的英文翻译

基于Tortoise ORM实现，使用异步操作
"""

import logging
import re
from typing import Dict

from app.models.character import Character
from app.models.terminology import Terminology

logger = logging.getLogger(__name__)


async def annotate_chapter_text(text: str, project_id: str) -> str:
    """
    将章节文本中的角色和术语直接替换为对应的英文翻译。

    Args:
        text: 原始章节文本
        project_id: 项目ID

    Returns:
        str: 部分翻译（角色和术语被替换为英文）后的文本
    """
    try:
        logger.info(
            f"开始直接替换项目 {project_id} 文本中的角色和术语为英文，长度: {len(text)}"
        )

        # 获取角色和术语数据
        characters_map = await _get_characters_mapping(project_id)
        terms_map = await _get_terms_mapping(project_id)

        logger.info(f"角色： {characters_map}")
        logger.info(f"术语： {terms_map}")

        replaced_text = text

        # 1. 替换角色
        # 将所有角色名按长度降序排序，构建一个大的正则表达式
        char_names = sorted(characters_map.keys(), key=len, reverse=True)
        if char_names:
            char_pattern = re.compile("|".join(re.escape(name) for name in char_names))
            # 使用 re.sub 和一个替换函数，直接返回 map 中的英文 value
            replaced_text = char_pattern.sub(
                lambda match: characters_map[match.group(0)], replaced_text
            )

        # 2. 替换术语
        # 获取不与角色名冲突的术语，同样按长度降序排序并构建正则表达式
        term_names = sorted(
            [name for name in terms_map.keys() if name not in characters_map],
            key=len,
            reverse=True,
        )
        if term_names:
            term_pattern = re.compile("|".join(re.escape(name) for name in term_names))
            # 在已经替换完角色的文本上，进行术语替换
            replaced_text = term_pattern.sub(
                lambda match: terms_map[match.group(0)], replaced_text
            )

        logger.info("文本中的角色和术语已直接替换为英文。")
        return replaced_text

    except Exception as e:
        logger.error(f"直接替换角色和术语失败: {e}")
        return text  # 如果替换失败，返回原文


async def _get_characters_mapping(project_id: str) -> Dict[str, str]:
    """
    获取项目的角色名称映射（中文->英文）。

    Args:
        project_id: 项目ID

    Returns:
        Dict[str, str]: 角色映射字典
    """
    characters_map = {}
    try:
        # 加载角色主名映射
        characters = await Character.filter(project_id=project_id).all()

        for character in characters:
            if character.name and character.translation:
                characters_map[character.name] = character.translation

        logger.info(f"加载了 {len(characters_map)} 个主要角色名称作为基础映射。")

        logger.info(f"最终角色映射总数: {len(characters_map)} 个。")

    except Exception as e:
        logger.error(f"获取角色映射失败: {e}")

    return characters_map


async def _get_terms_mapping(project_id: str) -> Dict[str, str]:
    """
    获取项目的术语映射（中文->英文）

    Args:
        project_id: 项目ID

    Returns:
        Dict[str, str]: 术语映射字典
    """
    terms_map = {}

    try:
        # 获取所有术语
        terms = await Terminology.filter(project_id=project_id).all()

        for term in terms:
            if term.term and term.translation:
                terms_map[term.term] = term.translation

        logger.info(f"获取术语映射: {len(terms_map)}个")

    except Exception as e:
        logger.error(f"获取术语映射失败: {e}")

    return terms_map


def get_annotation_stats(text: str) -> Dict[str, int]:
    """
    获取文本中的标注统计信息

    Args:
        text: 文本内容

    Returns:
        Dict[str, int]: 统计信息
    """
    return {
        "character_annotations": len(re.findall(r"\[CHAR:[^\]]+\]", text)),
        "term_annotations": len(re.findall(r"\[TERM:[^\]]+\]", text)),
        "total_annotations": len(re.findall(r"\[(CHAR|TERM):[^\]]+\]", text)),
    }
