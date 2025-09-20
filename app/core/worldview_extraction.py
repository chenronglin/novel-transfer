#!/usr/bin/env python3
"""
世界观提取核心业务逻辑模块
用于单独测试世界观提取功能，不依赖Celery任务框架
"""

import os
import json
import logging
from typing import Dict, Any, Optional, List
from app.models.chapter import Chapter
from app.models.project import Project
from app.openai import OpenAIService

logger = logging.getLogger(__name__)


class WorldviewExtractor:
    """
    世界观提取器
    负责从项目文本中提取世界观信息的业务逻辑
    """

    def __init__(self, cache_enabled: bool = True):
        """
        初始化世界观提取器

        Args:
            cache_enabled: 是否启用缓存功能
        """
        self.cache_enabled = cache_enabled
        self.ai_service = OpenAIService()

    async def extract_worldview_from_project(self, project_id: str, force_re_extract: bool = False, progress_callback=None, ai_model: str = "gpt-5-mini", temperature: float = 0.3) -> Dict[str, Any]:
        """
        从项目中提取世界观信息（基于项目所有章节）

        Args:
            project_id: 项目ID
            force_re_extract: 是否强制重新提取
            progress_callback: 进度回调函数

        Returns:
            提取的世界观信息

        Raises:
            Exception: 提取失败时抛出异常
        """
        try:
            if progress_callback:
                await progress_callback(10.0, "开始世界观提取")

            # 定义缓存文件路径
            cache_file = self._get_cache_file_path(project_id)
            result = None

            # 检查缓存是否存在
            if self.cache_enabled and not force_re_extract and os.path.exists(cache_file):
                if progress_callback:
                    await progress_callback(30.0, "发现缓存，从缓存加载世界观信息")
                result = self._load_from_cache(cache_file)
                logger.info(f"从缓存加载世界观: {cache_file}")

            if not result:
                if force_re_extract:
                    logger.info("强制重新提取世界观信息")

                if progress_callback:
                    await progress_callback(20.0, "获取项目所有章节")

                # 获取项目的所有章节
                from app.models.chapter import Chapter

                chapters = await Chapter.filter(project_id=project_id).order_by("chapter_number").all()

                if not chapters:
                    raise Exception(f"项目 {project_id} 没有找到章节数据")

                # 合并章节文本作为分析输入
                project_text = self._merge_chapter_texts(chapters)
                if not project_text.strip():
                    raise Exception(f"项目 {project_id} 的章节内容为空")

                # 使用AI服务提取世界观信息
                if progress_callback:
                    await progress_callback(50.0, "AI分析项目内容提取世界观")

                result = await self._extract_worldview_with_ai(project_text, ai_model, temperature)

                # 保存到缓存
                if self.cache_enabled:
                    self._save_to_cache(cache_file, result)

            if not result:
                raise Exception("无法获取世界观信息")

            if progress_callback:
                await progress_callback(80.0, "保存世界观信息到数据库")

            # 更新项目的世界观字段
            project = await Project.get(id=project_id)
            project.world_views = result
            await project.save()

            if progress_callback:
                await progress_callback(100.0, "世界观提取完成")

            return {
                "project_id": project_id,
                "extraction_data": result,
                "status": "completed",
                "task_type": "worldview_extraction",
                "updated_project": True,
            }

        except Exception as e:
            logger.error(f"世界观提取失败: {str(e)}")
            raise Exception(f"世界观提取失败: {str(e)}")

    def _get_cache_file_path(self, project_id: str) -> str:
        """获取缓存文件路径"""
        from app.config import settings

        cache_dir = settings.cache_path
        return os.path.join(cache_dir, f"{project_id}_worldview.json")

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

            logger.info(f"世界观信息已缓存到: {cache_file}")
        except Exception as e:
            logger.warning(f"缓存保存失败: {e}")

    def _merge_chapter_texts(self, chapters: List[Chapter]) -> str:
        """合并章节文本"""
        texts = []
        for chapter in chapters:
            if chapter.original_text:
                texts.append(chapter.original_text)

        return "\n".join(texts)

    async def _extract_worldview_with_ai(self, project_text: str, ai_model: str = "gpt-5-mini", temperature: float = 0.3) -> Dict[str, Any]:
        """使用AI服务提取世界观信息"""
        try:
            result = await self.ai_service.extract_information(
                text=project_text,
                genre="通用",
                template_type="worldview_analysis",  # 使用数据库中正确的模板类型
                model=ai_model,
                temperature=temperature,
            )

            if not result or not isinstance(result, dict):
                raise Exception("AI服务返回无效结果")

            return result

        except Exception as e:
            logger.error(f"AI世界观提取失败: {str(e)}")
            raise Exception(f"AI世界观提取失败: {str(e)}")


async def extract_worldview_core(
    project_id: str,
    ai_model: str = "gpt-5-mini",
    temperature: float = 0.3,
    force_re_extract: bool = False,
    cache_enabled: bool = True,
    progress_callback=None,
) -> Dict[str, Any]:
    """
    世界观提取核心函数

    这是一个独立的函数，不依赖Celery任务框架，
    可以直接调用以测试世界观提取功能。

    Args:
        project_id: 项目ID
        ai_model: AI模型名称
        temperature: AI模型温度参数
        force_re_extract: 是否强制重新提取
        cache_enabled: 是否启用缓存
        progress_callback: 进度回调函数，接收(进度百分比, 描述)参数

    Returns:
        提取的世界观信息

    Example:
        >>> result = await extract_worldview_core("test_project")
        >>> print(result["extraction_data"])
    """
    extractor = WorldviewExtractor(cache_enabled=cache_enabled)

    return await extractor.extract_worldview_from_project(
        project_id=project_id,
        force_re_extract=force_re_extract,
        progress_callback=progress_callback,
        ai_model=ai_model,
        temperature=temperature,
    )
