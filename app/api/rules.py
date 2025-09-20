"""规则管理API接口"""

from typing import Optional

from fastapi import APIRouter, status
from pydantic import BaseModel, Field

from app.models import Project, Rule

from .utils import error_response, success_response

router = APIRouter(tags=["规则管理"])


class RuleCreateRequest(BaseModel):
    """创建规则请求体"""

    name: str = Field(..., description="规则名称")
    translation: Optional[str] = Field(None, description="规则翻译")
    description: Optional[str] = Field(None, description="规则描述")


class RuleUpdateRequest(BaseModel):
    """更新规则请求体"""

    name: Optional[str] = Field(None, description="规则名称")
    translation: Optional[str] = Field(None, description="规则翻译")
    description: Optional[str] = Field(None, description="规则描述")


@router.get("/projects/{project_id}/rules")
async def list_rules(project_id: str):
    """获取项目规则列表"""
    project = await Project.get_or_none(id=project_id)
    if not project:
        return error_response("PROJECT_NOT_FOUND", "项目不存在", status_code=status.HTTP_404_NOT_FOUND)

    rules = await Rule.filter(project_id=project_id).order_by("id")
    items = [
        {
            "id": rule.id,
            "name": rule.name,
            "translation": rule.translation,
            "description": rule.description,
        }
        for rule in rules
    ]

    return success_response(data={"items": items, "total": len(items)})


@router.post("/projects/{project_id}/rules", status_code=status.HTTP_201_CREATED)
async def create_rule(project_id: str, payload: RuleCreateRequest):
    """创建规则"""
    project = await Project.get_or_none(id=project_id)
    if not project:
        return error_response("PROJECT_NOT_FOUND", "项目不存在", status_code=status.HTTP_404_NOT_FOUND)

    rule = await Rule.create(
        project=project,
        name=payload.name,
        translation=payload.translation,
        description=payload.description,
    )

    return success_response(
        data={
            "id": rule.id,
            "name": rule.name,
            "translation": rule.translation,
            "description": rule.description,
        },
        message="规则创建成功",
        status_code=status.HTTP_201_CREATED,
    )


@router.put("/rules/{rule_id}")
async def update_rule(rule_id: int, payload: RuleUpdateRequest):
    """更新规则"""
    rule = await Rule.get_or_none(id=rule_id)
    if not rule:
        return error_response("RULE_NOT_FOUND", "规则不存在", status_code=status.HTTP_404_NOT_FOUND)

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(rule, field, value)

    await rule.save()
    await rule.refresh_from_db()

    return success_response(data={
        "id": rule.id,
        "name": rule.name,
        "translation": rule.translation,
        "description": rule.description,
    }, message="规则更新成功")


@router.delete("/rules/{rule_id}")
async def delete_rule(rule_id: int):
    """删除规则"""
    rule = await Rule.get_or_none(id=rule_id)
    if not rule:
        return error_response("RULE_NOT_FOUND", "规则不存在", status_code=status.HTTP_404_NOT_FOUND)

    await rule.delete()
    return success_response(message="规则已删除")
