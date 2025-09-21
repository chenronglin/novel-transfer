"""翻译相关API接口"""

from typing import Optional

from fastapi import APIRouter, Query, status
from pydantic import BaseModel, Field

from app.models import Chapter, Translation
from app.models.enums import TranslationStatus

from .utils import error_response, success_response

router = APIRouter(tags=["翻译管理"])


@router.get("/translations")
async def query_translations(
    project_id: Optional[str] = Query(None, alias="projectId", description="项目ID"),
    chapter_id: Optional[int] = Query(None, alias="chapterId", description="章节ID"),
    language: Optional[str] = Query(None, description="目标语言代码"),
    status_value: Optional[str] = Query(None, alias="status", description="翻译状态"),
):
    """根据查询条件获取翻译列表"""

    filters = {}
    if chapter_id is not None:
        filters["chapter_id"] = chapter_id

    if language:
        filters["target_language"] = language.lower()

    if status_value:
        normalized_status = status_value.lower()
        valid_status = {item.value for item in TranslationStatus}
        if normalized_status not in valid_status:
            return error_response("TRANSLATION_STATUS_INVALID", "翻译状态无效")
        filters["status"] = normalized_status

    query = Translation.filter(**filters).select_related("chapter")

    if project_id:
        query = query.filter(chapter__project_id=project_id)

    translations = await query.order_by("chapter_id", "target_language")

    items = []
    for translation in translations:
        chapter = translation.chapter
        items.append(
            {
                "id": translation.id,
                "project_id": chapter.project_id if chapter else None,
                "chapter_id": translation.chapter_id,
                "original_text": chapter.original_text if chapter else None,
                "target_language": translation.target_language,
                "status": translation.status,
                "translated_text": translation.translated_text,
                "created_at": translation.created_at,
                "updated_at": translation.updated_at,
            }
        )

    return success_response(data={"items": items, "total": len(items)})


class TranslationUpdateRequest(BaseModel):
    """更新翻译请求体"""

    translated_text: Optional[str] = Field(None, description="最终翻译文本")
    status: Optional[str] = Field(None, description="翻译状态")
    notes: Optional[str] = Field(None, description="审核备注")
    first_round_translation: Optional[str] = Field(None, description="第一轮翻译结果")
    optimized_translation: Optional[str] = Field(None, description="二轮优化结果")
    translation_model: Optional[str] = Field(None, description="翻译模型名称")


@router.get("/chapters/{chapter_id}/translations")
async def list_translations(chapter_id: int):
    """获取章节的翻译列表"""
    chapter = await Chapter.get_or_none(id=chapter_id)
    if not chapter:
        return error_response("CHAPTER_NOT_FOUND", "章节不存在", status_code=status.HTTP_404_NOT_FOUND)

    translations = await Translation.filter(chapter_id=chapter_id).order_by("target_language")
    items = [
        {
            "id": translation.id,
            "target_language": translation.target_language,
            "status": translation.status,
            "created_at": translation.created_at,
            "updated_at": translation.updated_at,
        }
        for translation in translations
    ]

    return success_response(data={"items": items, "total": len(items)})


@router.get("/translations/{translation_id}")
async def get_translation_detail(translation_id: int):
    """获取翻译详情"""
    translation = await Translation.get_or_none(id=translation_id)
    if not translation:
        return error_response("TRANSLATION_NOT_FOUND", "翻译记录不存在", status_code=status.HTTP_404_NOT_FOUND)

    data = {
        "id": translation.id,
        "chapter_id": translation.chapter_id,
        "target_language": translation.target_language,
        "first_round_translation": translation.first_round_translation,
        "optimized_translation": translation.optimized_translation,
        "translated_text": translation.translated_text,
        "translation_model": translation.translation_model,
        "status": translation.status,
        "notes": translation.notes,
        "created_at": translation.created_at,
        "updated_at": translation.updated_at,
    }
    return success_response(data=data)


@router.put("/translations/{translation_id}")
async def update_translation(translation_id: int, payload: TranslationUpdateRequest):
    """更新翻译记录"""
    translation = await Translation.get_or_none(id=translation_id)
    if not translation:
        return error_response("TRANSLATION_NOT_FOUND", "翻译记录不存在", status_code=status.HTTP_404_NOT_FOUND)

    update_data = payload.model_dump(exclude_unset=True)

    if "status" in update_data:
        status_value = update_data["status"]
        if status_value not in {item.value for item in TranslationStatus}:
            return error_response("TRANSLATION_QUALITY_FAILED", "翻译状态无效")
        translation.status = status_value

    for field in [
        "translated_text",
        "notes",
        "first_round_translation",
        "optimized_translation",
        "translation_model",
    ]:
        if field in update_data:
            setattr(translation, field, update_data[field])

    await translation.save()
    await translation.refresh_from_db()

    return success_response(data={
        "id": translation.id,
        "chapter_id": translation.chapter_id,
        "target_language": translation.target_language,
        "translated_text": translation.translated_text,
        "status": translation.status,
        "notes": translation.notes,
        "updated_at": translation.updated_at,
    }, message="翻译更新成功")
