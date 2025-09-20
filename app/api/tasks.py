"""任务查询API接口"""

from typing import Optional

from fastapi import APIRouter, Query

from app.models import Task

from .utils import error_response, success_response

router = APIRouter(tags=["任务管理"])


@router.get("/tasks")
async def list_tasks(
    project_id: Optional[str] = Query(None, description="项目ID过滤"),
    status: Optional[str] = Query(None, description="任务状态"),
    page: int = Query(1, ge=1, description="页码"),
    limit: int = Query(20, ge=1, le=100, description="每页数量"),
):
    """获取任务列表"""
    query = Task.all()
    if project_id:
        query = query.filter(project_id=project_id)
    if status:
        query = query.filter(status=status)

    total = await query.count()
    offset = (page - 1) * limit
    tasks = await query.order_by("-created_at").offset(offset).limit(limit)

    items = [
        {
            "id": task.id,
            "project_id": task.project_id,
            "task_type": task.task_type,
            "status": task.status,
            "progress": float(task.progress or 0),
            "metadata": task.metadata or {},
            "created_at": task.created_at,
            "updated_at": task.updated_at,
        }
        for task in tasks
    ]

    return success_response(
        data={
            "items": items,
            "total": total,
            "page": page,
            "limit": limit,
        }
    )


@router.get("/tasks/{task_id}")
async def get_task_detail(task_id: int):
    """获取任务详情"""
    task = await Task.get_or_none(id=task_id)
    if not task:
        return error_response("TASK_NOT_FOUND", "任务不存在", status_code=404)

    data = {
        "id": task.id,
        "project_id": task.project_id,
        "task_type": task.task_type,
        "status": task.status,
        "progress": float(task.progress or 0),
        "metadata": task.metadata or {},
        "created_at": task.created_at,
        "updated_at": task.updated_at,
    }

    return success_response(data=data)
