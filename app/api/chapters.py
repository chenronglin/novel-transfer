"""章节相关API接口"""

from collections import defaultdict
from typing import Optional

from fastapi import APIRouter, Query, status
from pydantic import BaseModel, Field
from tortoise.expressions import Q
from tortoise.functions import Length

from app.models import Chapter, Project, Translation

from .utils import error_response, success_response

router = APIRouter(tags=["章节管理"])


class ChapterUpdateRequest(BaseModel):
    """更新章节请求体"""

    title: Optional[str] = Field(None, description="章节标题")
    summary: Optional[str] = Field(None, description="章节概要")
    original_text: Optional[str] = Field(None, description="章节原文")


@router.get("/projects/{project_id}/chapters")
async def list_project_chapters(
    project_id: str,
    page: int = Query(1, ge=1, description="页码"),
    limit: int = Query(20, ge=1, le=100, description="每页数量"),
):
    """获取项目章节列表"""
    project = await Project.get_or_none(id=project_id)
    if not project:
        return error_response("PROJECT_NOT_FOUND", "项目不存在", status_code=status.HTTP_404_NOT_FOUND)

    query = Chapter.filter(project_id=project_id)
    total = await query.count()
    offset = (page - 1) * limit
    chapters = await query.order_by("chapter_number").offset(offset).limit(limit)

    chapter_ids = [chapter.id for chapter in chapters]
    translated_languages_map: dict[int, list[str]] = {}

    if chapter_ids:
        language_sets = defaultdict(set)
        translations = await (
            Translation.filter(
                chapter_id__in=chapter_ids,
                status="completed",
                translated_text__not_isnull=True,
            )
            .annotate(text_length=Length("translated_text"))
            .filter(Q(text_length__gt=10))
            .values_list("chapter_id", "target_language")
        )
        for chapter_id, target_language in translations:
            if not target_language:
                continue
            language_sets[chapter_id].add(target_language)

        translated_languages_map = {chapter_id: sorted(languages) for chapter_id, languages in language_sets.items()}

    items = []
    for chapter in chapters:
        languages = translated_languages_map.get(chapter.id, [])
        chapter.translated_languages = languages

        lower_languages = [language.lower() for language in languages]
        has_english_translation = any(language.startswith("en") for language in lower_languages)
        minor_language_translations = [
            language for language, lower in zip(languages, lower_languages) if not lower.startswith("en")
        ]

        items.append(
            {
                "id": chapter.id,
                "chapter_number": chapter.chapter_number,
                "title": chapter.title,
                "word_count": chapter.word_count,
                "summary": chapter.summary,
                "created_at": chapter.created_at,
                "has_english_translation": has_english_translation,
                "minor_language_translations": minor_language_translations,
            }
        )

    return success_response(
        data={
            "items": items,
            "total": total,
            "page": page,
            "limit": limit,
        }
    )


@router.get("/chapters/{chapter_id}")
async def get_chapter_detail(chapter_id: int):
    """获取章节详情"""
    chapter = await Chapter.filter(id=chapter_id).prefetch_related("translations").first()
    if not chapter:
        return error_response("CHAPTER_NOT_FOUND", "章节不存在", status_code=status.HTTP_404_NOT_FOUND)

    chapter_data = {
        "id": chapter.id,
        "project_id": chapter.project_id,
        "chapter_number": chapter.chapter_number,
        "title": chapter.title,
        "original_text": chapter.original_text,
        "summary": chapter.summary,
        "word_count": chapter.word_count,
        "translations": [
            {
                "id": translation.id,
                "target_language": translation.target_language,
                "status": translation.status,
                "translated_text": translation.translated_text,
                "first_round_translation": translation.first_round_translation,
                "optimized_translation": translation.optimized_translation,
                "notes": translation.notes,
            }
            for translation in chapter.translations
        ],
    }

    return success_response(data=chapter_data)


@router.put("/chapters/{chapter_id}")
async def update_chapter(chapter_id: int, payload: ChapterUpdateRequest):
    """更新章节信息"""
    chapter = await Chapter.get_or_none(id=chapter_id)
    if not chapter:
        return error_response("CHAPTER_NOT_FOUND", "章节不存在", status_code=status.HTTP_404_NOT_FOUND)

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(chapter, field, value)
        if field == "original_text" and value is not None:
            chapter.word_count = len(value)

    await chapter.save()
    await chapter.refresh_from_db()

    return success_response(data={
        "id": chapter.id,
        "chapter_number": chapter.chapter_number,
        "title": chapter.title,
        "summary": chapter.summary,
        "original_text": chapter.original_text,
        "word_count": chapter.word_count,
    }, message="章节更新成功")
