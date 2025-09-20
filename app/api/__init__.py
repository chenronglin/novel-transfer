"""API 路由聚合"""

from fastapi import APIRouter

from .chapters import router as chapters_router
from .characters import router as characters_router
from .exports import router as exports_router
from .projects import router as projects_router
from .rules import router as rules_router
from .task_triggers import router as task_triggers_router
from .tasks import router as tasks_router
from .terminologies import router as terminologies_router
from .translations import router as translations_router

api_router = APIRouter(prefix="/api")

api_router.include_router(projects_router)
api_router.include_router(chapters_router)
api_router.include_router(translations_router)
api_router.include_router(characters_router)
api_router.include_router(terminologies_router)
api_router.include_router(rules_router)
api_router.include_router(tasks_router)
api_router.include_router(task_triggers_router)
api_router.include_router(exports_router)

__all__ = ["api_router"]
