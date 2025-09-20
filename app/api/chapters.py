"""章节相关API接口"""

from typing import Optional

from fastapi import APIRouter, Query, status
from pydantic import BaseModel, Field

from app.models import Chapter, Project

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

    items = [
        {
            "id": chapter.id,
            "chapter_number": chapter.chapter_number,
            "title": chapter.title,
            "word_count": chapter.word_count,
            "summary": chapter.summary,
            "created_at": chapter.created_at,
        }
        for chapter in chapters
    ]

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
