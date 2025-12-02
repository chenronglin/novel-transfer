#!/usr/bin/env python3
"""
章节摘要和人物、术语提取核心业务逻辑模块
用于单独测试章节摘要和人物、术语提取功能，不依赖Celery任务框架
"""

import os
import json
import logging
from typing import Dict, Any, Optional, List
from app.models.chapter import Chapter
from app.models.character import Character
from app.models.terminology import Terminology
from app.openai import OpenAIService

logger = logging.getLogger(__name__)


class ChapterSummaryAndCharactersExtractor:
    """
    章节摘要和人物提取器
    负责从章节文本中提取摘要和人物信息的业务逻辑
    """

    def __init__(self, cache_enabled: bool = True):
        """
        初始化章节摘要和人物提取器

        Args:
            cache_enabled: 是否启用缓存功能
        """
        self.cache_enabled = cache_enabled
        self.ai_service = OpenAIService()

    async def extract_from_chapters(
        self,
        project_id: str,
        limit_chapters: Optional[int] = None,
        chapter_ids: Optional[List[int]] = None,
        ai_model: str = "gpt-5-mini",
        temperature: float = 0.3,
        force_re_extract: bool = False,
        progress_callback=None,
    ) -> Dict[str, Any]:
        """
        从项目的章节中提取摘要和人物信息

        Args:
            project_id: 项目ID
            limit_chapters: 限制处理的章节数量
            chapter_ids: 指定章节ID列表
            ai_model: AI模型名称
            temperature: AI模型温度参数
            force_re_extract: 是否强制重新提取
            progress_callback: 进度回调函数

        Returns:
            提取结果

        Raises:
            Exception: 提取失败时抛出异常
        """
        try:
            if progress_callback:
                await progress_callback(10.0, "开始章节摘要和人物提取")

            # 获取项目的所有章节
            from app.models.chapter import Chapter

            if chapter_ids:
                # 按指定章节ID获取
                chapters = []
                for chapter_id in chapter_ids:
                    try:
                        chapter = await Chapter.get(
                            id=chapter_id, project_id=project_id
                        )
                        chapters.append(chapter)
                    except Exception:
                        logger.warning(f"章节 {chapter_id} 不存在，跳过")
                        continue
                # 按章节号排序
                chapters.sort(key=lambda x: x.chapter_number)
            else:
                # 获取所有章节
                chapters = (
                    await Chapter.filter(project_id=project_id)
                    .order_by("chapter_number")
                    .all()
                )

            if not chapters:
                raise Exception(f"项目 {project_id} 没有找到章节数据")

            # 限制处理的章节数量
            if limit_chapters:
                chapters = chapters[:limit_chapters]

            total_chapters = len(chapters)
            logger.info(f"准备处理 {total_chapters} 个章节")

            extracted_characters = {}  # 存储所有提取的角色
            extracted_terminologies = {}  # 存储所有提取的术语
            updated_chapters = []  # 存储更新过的章节
            saved_characters_count = 0  # 保存的角色计数
            saved_terminologies_count = 0  # 保存的术语计数
            failed_chapters: List[int] = []  # 记录失败的章节

            for index, chapter in enumerate(chapters):
                chapter_num = chapter.chapter_number
                progress = 20.0 + (60.0 * index / total_chapters)

                try:
                    if progress_callback:
                        await progress_callback(progress, f"处理第 {chapter_num} 章")

                    # 检查缓存
                    cache_file = self._get_chapter_cache_file_path(
                        project_id, chapter_num
                    )
                    chapter_result = None

                    if (
                        self.cache_enabled
                        and not force_re_extract
                        and os.path.exists(cache_file)
                    ):
                        logger.info(f"从缓存加载第 {chapter_num} 章数据")
                        chapter_result = self._load_from_cache(cache_file)

                    if not chapter_result:
                        # 提取章节摘要和人物
                        if not chapter.original_text:
                            logger.warning(f"第 {chapter_num} 章内容为空，跳过处理")
                            continue

                        chapter_result = (
                            await self._extract_chapter_summary_and_characters(
                                chapter.original_text,
                                chapter_num,
                                chapter.title,
                                ai_model,
                                temperature,
                            )
                        )

                        # 保存到缓存
                        if self.cache_enabled:
                            self._save_to_cache(cache_file, chapter_result)

                    # 处理提取结果
                    if chapter_result:
                        # 立即保存角色和术语到数据库
                        (
                            char_count,
                            term_count,
                        ) = await self._process_and_save_chapter_result(
                            project_id,
                            chapter,
                            chapter_result,
                            extracted_characters,
                            extracted_terminologies,
                        )
                        saved_characters_count += char_count
                        saved_terminologies_count += term_count
                        updated_chapters.append(chapter)

                except Exception as chapter_error:
                    failed_chapters.append(chapter_num)
                    logger.error(
                        f"第 {chapter_num} 章处理失败，已跳过: {chapter_error}",
                        exc_info=True,
                    )
                    if progress_callback:
                        await progress_callback(
                            progress, f"第 {chapter_num} 章处理失败，已跳过"
                        )
                    continue

            if progress_callback:
                await progress_callback(85.0, "保存提取结果到数据库")

            if progress_callback:
                await progress_callback(100.0, "章节摘要和人物提取完成")

            return {
                "project_id": project_id,
                "processed_chapters": len(updated_chapters),
                "extracted_characters": saved_characters_count,
                "extracted_terminologies": saved_terminologies_count,
                "status": "completed",
                "task_type": "chapter_summary_and_characters_extraction",
                "chapters_updated": [ch.chapter_number for ch in updated_chapters],
                "chapters_failed": failed_chapters,
                "characters_saved": list(extracted_characters.keys()),
                "terminologies_saved": list(extracted_terminologies.keys()),
            }

        except Exception as e:
            logger.error(f"章节摘要和人物提取失败: {str(e)}")
            raise Exception(f"章节摘要和人物提取失败: {str(e)}")

    def _get_chapter_cache_file_path(self, project_id: str, chapter_num: int) -> str:
        """获取章节缓存文件路径"""
        from app.config import settings

        cache_dir = settings.cache_path
        return os.path.join(
            cache_dir, f"{project_id}_chapter_{chapter_num}_summary.json"
        )

    def _load_from_cache(self, cache_file: str) -> Optional[Dict[str, Any]]:
        """从缓存加载数据"""
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.warning(f"缓存加载失败: {e}")
            return None

    def _save_to_cache(self, cache_file: str, data: Dict[str, Any]) -> None:
        """保存数据到缓存"""
        try:
            cache_dir = os.path.dirname(cache_file)
            os.makedirs(cache_dir, exist_ok=True)

            with open(cache_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=4)

            logger.info(f"章节数据已缓存到: {cache_file}")
        except Exception as e:
            logger.warning(f"缓存保存失败: {e}")

    async def _extract_chapter_summary_and_characters(
        self,
        chapter_text: str,
        chapter_num: int,
        chapter_title: Optional[str] = None,
        ai_model: str = "x-ai/grok-4-fast",
        temperature: float = 0.3,
    ) -> Dict[str, Any]:
        """使用AI服务提取章节摘要和人物信息"""
        try:
            result = await self.ai_service.extract_information(
                text=chapter_text,
                genre="通用",
                template_type="chapter_analysis",
                model=ai_model,
                temperature=temperature,
            )

            if not result or not isinstance(result, dict):
                raise Exception("AI服务返回无效结果")

            # 验证必需字段
            required_fields = ["summary", "characters", "terminology"]
            for field in required_fields:
                if field not in result:
                    logger.warning(f"AI服务返回结果缺少字段: {field}，使用默认值")
                    if field == "summary":
                        result["summary"] = ""
                    elif field == "characters":
                        result["characters"] = {}
                    elif field == "terminology":
                        result["terminology"] = {}

            return result

        except Exception as e:
            logger.error(f"AI章节摘要和人物提取失败: {str(e)}")
            raise Exception(f"AI章节摘要和人物提取失败: {str(e)}")

    async def _process_and_save_chapter_result(
        self,
        project_id: str,
        chapter: Chapter,
        chapter_result: Dict[str, Any],
        extracted_characters: Dict[str, Any],
        extracted_terminologies: Dict[str, Any],
    ) -> tuple[int, int]:
        """
        处理章节提取结果并立即保存角色和术语到数据库

        Returns:
            tuple[int, int]: (保存的角色数量, 保存的术语数量)
        """
        # 更新章节摘要
        chapter.summary = chapter_result.get("summary", "")

        # 处理出场人物
        chapter_characters = chapter_result.get("characters", {})
        saved_characters_count = 0

        for char_name, char_info in chapter_characters.items():
            # 立即保存角色到数据库（如果不存在）
            if await self._save_character_if_not_exists(
                project_id, char_name, char_info, chapter.chapter_number
            ):
                saved_characters_count += 1
                extracted_characters[char_name] = char_info

        # 处理术语
        chapter_terminologies = chapter_result.get("terminology", {})
        saved_terminologies_count = 0

        for term, translation in chapter_terminologies.items():
            # 立即保存术语到数据库（如果不存在）
            if await self._save_terminology_if_not_exists(
                project_id, term, translation
            ):
                saved_terminologies_count += 1
                extracted_terminologies[term] = translation

        # 保存章节更新到数据库
        await chapter.save()

        return saved_characters_count, saved_terminologies_count

    async def _save_character_if_not_exists(
        self,
        project_id: str,
        char_name: str,
        char_info: Dict[str, Any],
        first_appearance_chapter: int,
    ) -> bool:
        """
        保存角色到数据库（使用原子操作，如果name相同则忽略）
        同时处理别名，将别名的zh和en作为独立角色记录保存

        Returns:
            bool: True表示新创建，False表示已存在被忽略
        """
        try:
            created_count = 0

            # 使用 get_or_create 原子操作创建主角色
            notes_info = {
                "role": char_info.get("role", "次要角色"),
                "aliases": char_info.get("aliases", []),
                "type": "main_character",
            }

            character, created = await Character.get_or_create(
                project_id=project_id,
                name=char_name,
                defaults={
                    "translation": char_info.get("english_name", ""),
                    "first_appearance_chapter": first_appearance_chapter,
                    "notes": str(notes_info),
                },
            )

            if created:
                logger.info(f"新创建角色: {character.name}")
                created_count += 1
            else:
                logger.info(f"角色 '{char_name}' 已存在，跳过创建")

            # 处理别名：将别名的zh和en作为独立角色记录保存
            aliases = char_info.get("aliases", [])
            if aliases and isinstance(aliases, list):
                for alias in aliases:
                    if isinstance(alias, dict):
                        zh_name = alias.get("zh", "").strip()
                        en_name = alias.get("en", "").strip()

                        # 保存中文别名作为角色（如果不为空且不重复）
                        if zh_name and zh_name != char_name:
                            alias_notes = {
                                "type": "alias",
                                "original_character": char_name,
                                "alias_info": alias,
                            }

                            alias_char, alias_created = await Character.get_or_create(
                                project_id=project_id,
                                name=zh_name,
                                defaults={
                                    "translation": en_name,
                                    "first_appearance_chapter": first_appearance_chapter,
                                    "notes": str(alias_notes),
                                },
                            )

                            if alias_created:
                                logger.info(f"新创建别名角色: {zh_name} -> {en_name}")
                                created_count += 1
                            else:
                                logger.info(f"别名角色 '{zh_name}' 已存在，跳过创建")

            return created_count > 0

        except Exception as e:
            logger.error(f"保存角色 {char_name} 失败: {str(e)}")
            return False

    async def _save_terminology_if_not_exists(
        self, project_id: str, term: str, translation: str
    ) -> bool:
        """
        保存术语到数据库（使用原子操作，如果term相同则忽略）

        Returns:
            bool: True表示新创建，False表示已存在被忽略
        """
        try:
            # 使用 get_or_create 原子操作创建术语
            terminology, created = await Terminology.get_or_create(
                project_id=project_id,
                term=term,
                defaults={
                    "translation": translation,
                    "description": "",  # 描述可以后续更新
                },
            )

            if created:
                logger.info(
                    f"新创建术语: {terminology.term} -> {terminology.translation}"
                )
                return True
            else:
                logger.info(f"术语 '{term}' 已存在，跳过创建")
                return False

        except Exception as e:
            logger.error(f"保存术语 {term} 失败: {str(e)}")
            return False


async def chapter_extraction_core(
    project_id: str,
    limit_chapters: Optional[int] = None,
    chapter_ids: Optional[List[int]] = None,
    ai_model: str = "gpt-5-mini",
    temperature: float = 0.3,
    force_re_extract: bool = False,
    cache_enabled: bool = True,
    progress_callback=None,
) -> Dict[str, Any]:
    """
    章节摘要和人物提取核心函数

    这是一个独立的函数，不依赖Celery任务框架，
    可以直接调用以测试章节摘要和人物提取功能。

    Args:
        project_id: 项目ID
        limit_chapters: 限制处理的章节数量
        chapter_ids: 指定章节ID列表
        ai_model: AI模型名称
        temperature: AI模型温度参数
        force_re_extract: 是否强制重新提取
        cache_enabled: 是否启用缓存
        progress_callback: 进度回调函数，接收(进度百分比, 描述)参数

    Returns:
        提取结果

    Example:
        >>> result = await chapter_extraction_core("test_project", limit_chapters=3)
        >>> print(result["processed_chapters"])
    """
    extractor = ChapterSummaryAndCharactersExtractor(cache_enabled=cache_enabled)

    return await extractor.extract_from_chapters(
        project_id=project_id,
        limit_chapters=limit_chapters,
        chapter_ids=chapter_ids,
        ai_model=ai_model,
        temperature=temperature,
        force_re_extract=force_re_extract,
        progress_callback=progress_callback,
    )
