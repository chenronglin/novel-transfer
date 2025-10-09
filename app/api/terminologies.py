"""术语管理API接口"""

from typing import Optional

from fastapi import APIRouter, Query, status
from pydantic import BaseModel, Field

from app.models import Project, Terminology

from .utils import error_response, success_response

router = APIRouter(tags=["术语管理"])


class TerminologyCreateRequest(BaseModel):
    """创建术语请求体"""

    term: str = Field(..., description="术语原文")
    translation: Optional[str] = Field(None, description="术语翻译")
    description: Optional[str] = Field(None, description="术语描述")
    notes: Optional[str] = Field(None, description="备注")


class TerminologyUpdateRequest(BaseModel):
    """更新术语请求体"""

    term: Optional[str] = Field(None, description="术语原文")
    translation: Optional[str] = Field(None, description="术语翻译")
    description: Optional[str] = Field(None, description="术语描述")
    notes: Optional[str] = Field(None, description="备注")


@router.get("/projects/{project_id}/terminologies")
async def list_terminologies(
    project_id: str,
    page: int = Query(1, ge=1, description="页码"),
    limit: int = Query(50, ge=1, le=1000, description="每页数量"),
):
    """获取项目术语列表"""
    project = await Project.get_or_none(id=project_id)
    if not project:
        return error_response("PROJECT_NOT_FOUND", "项目不存在", status_code=status.HTTP_404_NOT_FOUND)

    query = Terminology.filter(project_id=project_id)
    total = await query.count()
    offset = (page - 1) * limit
    items = await query.order_by("term").offset(offset).limit(limit)

    terminologies = [
        {
            "id": item.id,
            "term": item.term,
            "translation": item.translation,
            "description": item.description,
            "notes": item.notes,
        }
        for item in items
    ]

    return success_response(
        data={
            "items": terminologies,
            "total": total,
            "page": page,
            "limit": limit,
        }
    )


@router.post("/projects/{project_id}/terminologies", status_code=status.HTTP_201_CREATED)
async def create_terminology(project_id: str, payload: TerminologyCreateRequest):
    """创建术语"""
    project = await Project.get_or_none(id=project_id)
    if not project:
        return error_response("PROJECT_NOT_FOUND", "项目不存在", status_code=status.HTTP_404_NOT_FOUND)

    terminology = await Terminology.create(
        project=project,
        term=payload.term,
        translation=payload.translation,
        description=payload.description,
        notes=payload.notes,
    )

    return success_response(
        data={
            "id": terminology.id,
            "term": terminology.term,
            "translation": terminology.translation,
            "description": terminology.description,
            "notes": terminology.notes,
        },
        message="术语创建成功",
        status_code=status.HTTP_201_CREATED,
    )


@router.put("/terminologies/{terminology_id}")
async def update_terminology(terminology_id: int, payload: TerminologyUpdateRequest):
    """更新术语"""
    terminology = await Terminology.get_or_none(id=terminology_id)
    if not terminology:
        return error_response("TERMINOLOGY_NOT_FOUND", "术语不存在", status_code=status.HTTP_404_NOT_FOUND)

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(terminology, field, value)

    await terminology.save()
    await terminology.refresh_from_db()

    return success_response(
        data={
            "id": terminology.id,
            "term": terminology.term,
            "translation": terminology.translation,
            "description": terminology.description,
            "notes": terminology.notes,
        },
        message="术语更新成功",
    )


@router.delete("/terminologies/{terminology_id}")
async def delete_terminology(terminology_id: int):
    """删除术语"""
    terminology = await Terminology.get_or_none(id=terminology_id)
    if not terminology:
        return error_response("TERMINOLOGY_NOT_FOUND", "术语不存在", status_code=status.HTTP_404_NOT_FOUND)

    await terminology.delete()
    return success_response(message="术语已删除")
