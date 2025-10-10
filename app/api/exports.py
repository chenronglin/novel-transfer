"""导出文件查询API接口"""

from datetime import datetime
from pathlib import Path
from typing import List

from fastapi import APIRouter, status

from app.models import Project

from .utils import error_response, success_response

router = APIRouter(tags=["导出管理"])


@router.get("/exports/{project_id}")
async def list_exports(project_id: str):
    """获取项目导出文件列表"""

    project = await Project.get_or_none(id=project_id)

    if not project:
        return error_response("PROJECT_NOT_FOUND", "项目不存在", status_code=status.HTTP_404_NOT_FOUND)

    export_dir_candidates: List[Path] = [
        Path("storage/exports"),
        Path("exports"),
    ]

    entries = []

    for base_dir in export_dir_candidates:
        project_export_dir = base_dir / project_id

        if not project_export_dir.is_dir():
            continue

        for file_path in project_export_dir.glob("*.docx"):
            stat = file_path.stat()

            entries.append(
                {
                    "language": file_path.name,
                    "file_path": str(file_path),
                    "file_size": stat.st_size,
                    "created_at": datetime.fromtimestamp(stat.st_mtime),
                }
            )

    return success_response(data={"exports": entries})
