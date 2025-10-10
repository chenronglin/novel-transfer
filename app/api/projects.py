"""项目相关API接口"""

from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, Query, status
from pydantic import BaseModel, Field

from app.models import Project
from app.models.enums import ProjectStatus

from .utils import error_response, success_response


def _serialize_project(project: Project) -> Dict[str, Any]:
    """将项目实例序列化为响应数据"""
    return {
        "id": project.id,
        "name": project.name,
        "author": project.author,
        "genre": project.genre,
        "description": project.description,
        "status": project.status,
        "source_language": project.source_language,
        "target_languages": project.target_languages,
        "document_file": project.document_file,
        "word_count": project.word_count,
        "chapter_count": project.chapter_count,
        "world_views": project.world_views,
        "notes": project.notes,
        "created_at": project.created_at,
        "updated_at": project.updated_at,
    }


router = APIRouter(prefix="/projects", tags=["项目管理"])


class ProjectCreateRequest(BaseModel):
    """创建项目请求体"""

    name: str = Field(..., description="项目名称")
    author: Optional[str] = Field(None, description="作者")
    genre: str = Field(..., description="小说类型")
    description: Optional[str] = Field(None, description="项目描述")
    source_language: str = Field(..., description="源语言代码")
    target_languages: List[str] = Field(..., description="目标语言列表")
    document_file: Optional[str] = Field(None, description="原始文档路径")
    notes: Optional[str] = Field(None, description="备注信息")


class ProjectUpdateRequest(BaseModel):
    """更新项目请求体"""

    name: Optional[str] = Field(None, description="项目名称")
    author: Optional[str] = Field(None, description="作者")
    genre: Optional[str] = Field(None, description="小说类型")
    description: Optional[str] = Field(None, description="项目描述")
    status: Optional[str] = Field(None, description="项目状态")
    source_language: Optional[str] = Field(None, description="源语言")
    target_languages: Optional[List[str]] = Field(None, description="目标语言列表")
    document_file: Optional[str] = Field(None, description="文档文件路径")
    word_count: Optional[int] = Field(None, description="文档字数")
    chapter_count: Optional[int] = Field(None, description="章节数量")
    world_views: Optional[Dict[str, Any]] = Field(None, description="世界观信息")
    notes: Optional[str] = Field(None, description="备注信息")


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_project(payload: ProjectCreateRequest):
    """创建新项目"""
    if not payload.target_languages:
        return error_response("UNSUPPORTED_LANGUAGE", "目标语言列表不能为空")

    project_id = str(uuid4())
    project = await Project.create(
        id=project_id,
        name=payload.name,
        author=payload.author,
        genre=payload.genre,
        description=payload.description,
        status=ProjectStatus.CREATED.value,
        source_language=payload.source_language,
        target_languages=payload.target_languages,
        document_file=payload.document_file,
        notes=payload.notes,
    )

    return success_response(
        data=_serialize_project(project),
        message="项目创建成功",
        status_code=status.HTTP_201_CREATED,
    )


@router.get("")
async def list_projects(
    page: int = Query(1, ge=1, description="页码"),
    limit: int = Query(20, ge=1, le=100, description="每页数量"),
    status_filter: Optional[str] = Query(None, alias="status", description="项目状态"),
    genre: Optional[str] = Query(None, description="小说类型"),
    author: Optional[str] = Query(None, description="作者"),
    source_language: Optional[str] = Query(None, description="源语言(仅支持zh)"),
):
    """获取项目列表"""
    query = Project.all()
    if status_filter:
        query = query.filter(status=status_filter)
    if genre:
        query = query.filter(genre=genre)
    if author:
        query = query.filter(author__icontains=author)
    if source_language and source_language.lower() == "zh":
        query = query.filter(source_language__in=["zh", "ZH"])

    total = await query.count()
    offset = (page - 1) * limit
    items = await query.order_by("-created_at").offset(offset).limit(limit)

    data_items = [
        {
            "id": project.id,
            "name": project.name,
            "author": project.author,
            "genre": project.genre,
            "source_language": project.source_language,
            "status": project.status,
            "created_at": project.created_at,
        }
        for project in items
    ]

    return success_response(
        data={
            "items": data_items,
            "total": total,
            "page": page,
            "limit": limit,
        }
    )


@router.get("/{project_id}")
async def get_project_detail(project_id: str):
    """获取项目详情"""
    project = await Project.get_or_none(id=project_id)
    if not project:
        return error_response(
            "PROJECT_NOT_FOUND", "项目不存在", status_code=status.HTTP_404_NOT_FOUND
        )

    return success_response(data=_serialize_project(project))


@router.put("/{project_id}")
async def update_project(project_id: str, payload: ProjectUpdateRequest):
    """更新项目信息"""
    project = await Project.get_or_none(id=project_id)
    if not project:
        return error_response(
            "PROJECT_NOT_FOUND", "项目不存在", status_code=status.HTTP_404_NOT_FOUND
        )

    update_data = payload.model_dump(exclude_unset=True)

    if "status" in update_data:
        status_value = update_data["status"]
        if status_value not in {item.value for item in ProjectStatus}:
            return error_response("INVALID_PROJECT_STATUS", "项目状态不允许此操作")
        project.status = status_value

    for field in [
        "name",
        "author",
        "genre",
        "description",
        "source_language",
        "target_languages",
        "document_file",
        "word_count",
        "chapter_count",
        "world_views",
        "notes",
    ]:
        if field in update_data and field != "status":
            setattr(project, field, update_data[field])

    await project.save()
    await project.refresh_from_db()
    return success_response(data=_serialize_project(project), message="项目更新成功")


@router.delete("/{project_id}")
async def delete_project(project_id: str):
    """删除项目"""
    project = await Project.get_or_none(id=project_id)
    if not project:
        return error_response(
            "PROJECT_NOT_FOUND", "项目不存在", status_code=status.HTTP_404_NOT_FOUND
        )

    await project.delete()
    return success_response(message="项目已删除")
