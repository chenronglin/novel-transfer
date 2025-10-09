"""角色管理API接口"""

from typing import Optional

from fastapi import APIRouter, Query, status
from pydantic import BaseModel, Field

from app.models import Character, Project

from .utils import error_response, success_response

router = APIRouter(tags=["角色管理"])


class CharacterCreateRequest(BaseModel):
    """创建角色请求体"""

    name: str = Field(..., description="角色名称")
    translation: Optional[str] = Field(None, description="角色翻译")
    first_appearance_chapter: Optional[int] = Field(None, description="首次出现章节")
    notes: Optional[str] = Field(None, description="备注")


class CharacterUpdateRequest(BaseModel):
    """更新角色请求体"""

    name: Optional[str] = Field(None, description="角色名称")
    translation: Optional[str] = Field(None, description="角色翻译")
    first_appearance_chapter: Optional[int] = Field(None, description="首次出现章节")
    notes: Optional[str] = Field(None, description="备注")


@router.get("/projects/{project_id}/characters")
async def list_characters(
    project_id: str,
    page: int = Query(1, ge=1, description="页码"),
    limit: int = Query(50, ge=1, le=1000, description="每页数量"),
):
    """获取项目角色列表"""
    project = await Project.get_or_none(id=project_id)
    if not project:
        return error_response("PROJECT_NOT_FOUND", "项目不存在", status_code=status.HTTP_404_NOT_FOUND)

    query = Character.filter(project_id=project_id)
    total = await query.count()
    offset = (page - 1) * limit
    items = await query.order_by("name").offset(offset).limit(limit)

    characters = [
        {
            "id": item.id,
            "name": item.name,
            "translation": item.translation,
            "first_appearance_chapter": item.first_appearance_chapter,
            "notes": item.notes,
        }
        for item in items
    ]

    return success_response(
        data={
            "items": characters,
            "total": total,
            "page": page,
            "limit": limit,
        }
    )


@router.post("/projects/{project_id}/characters", status_code=status.HTTP_201_CREATED)
async def create_character(project_id: str, payload: CharacterCreateRequest):
    """为项目创建角色"""
    project = await Project.get_or_none(id=project_id)
    if not project:
        return error_response("PROJECT_NOT_FOUND", "项目不存在", status_code=status.HTTP_404_NOT_FOUND)

    character = await Character.create(
        project=project,
        name=payload.name,
        translation=payload.translation,
        first_appearance_chapter=payload.first_appearance_chapter,
        notes=payload.notes,
    )

    return success_response(
        data={
            "id": character.id,
            "name": character.name,
            "translation": character.translation,
            "first_appearance_chapter": character.first_appearance_chapter,
            "notes": character.notes,
        },
        message="角色创建成功",
        status_code=status.HTTP_201_CREATED,
    )


@router.put("/characters/{character_id}")
async def update_character(character_id: int, payload: CharacterUpdateRequest):
    """更新角色信息"""
    character = await Character.get_or_none(id=character_id)
    if not character:
        return error_response("CHARACTER_NOT_FOUND", "角色不存在", status_code=status.HTTP_404_NOT_FOUND)

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(character, field, value)

    await character.save()
    await character.refresh_from_db()

    return success_response(
        data={
            "id": character.id,
            "name": character.name,
            "translation": character.translation,
            "first_appearance_chapter": character.first_appearance_chapter,
            "notes": character.notes,
        },
        message="角色更新成功",
    )


@router.delete("/characters/{character_id}")
async def delete_character(character_id: int):
    """删除角色"""
    character = await Character.get_or_none(id=character_id)
    if not character:
        return error_response("CHARACTER_NOT_FOUND", "角色不存在", status_code=status.HTTP_404_NOT_FOUND)

    await character.delete()
    return success_response(message="角色已删除")
