"""异步任务触发API接口"""

from pathlib import Path
from typing import Dict, List, Optional

from fastapi import APIRouter, status
from pydantic import BaseModel, Field

from app.models import Project, Task
from app.models.enums import ProjectStatus, TaskStatus, TaskType
from app.tasks.novel_tasks import (
    export_translations_to_word,
    extract_chapters,
    extract_worldview,
    process_novel_document,
    translate_chapter_to_english,
    translate_chapter_to_multilingual,
)

from .utils import error_response, success_response

# 兼容核心模块旧函数名，避免 ImportError
try:
    import app.core.worldview_extraction as _worldview_module

    if not hasattr(_worldview_module, "worldview_extraction_core"):
        _worldview_module.worldview_extraction_core = _worldview_module.extract_worldview_core
except Exception:  # pragma: no cover - 仅防御性处理
    pass

router = APIRouter(tags=["任务触发"])


class DocumentProcessRequest(BaseModel):
    project_id: str = Field(..., description="项目ID")


class WorldviewTaskOptions(BaseModel):
    ai_model: Optional[str] = Field("gpt-5-mini", description="AI模型")
    temperature: Optional[float] = Field(0.3, description="采样温度")
    force_re_extract: Optional[bool] = Field(False, description="是否强制重新提取")
    cache_enabled: Optional[bool] = Field(True, description="是否启用缓存")


class WorldviewTaskRequest(BaseModel):
    project_id: str = Field(..., description="项目ID")
    metadata: WorldviewTaskOptions = Field(default_factory=WorldviewTaskOptions, description="任务参数")


class ChapterExtractionOptions(WorldviewTaskOptions):
    chapter_ids: Optional[List[int]] = Field(None, description="指定章节ID列表")


class ChapterExtractionRequest(BaseModel):
    project_id: str = Field(..., description="项目ID")
    metadata: ChapterExtractionOptions = Field(default_factory=ChapterExtractionOptions, description="任务参数")


class TranslationOptions(BaseModel):
    ai_model: Optional[str] = Field("gpt-5-mini", description="AI模型")
    temperature: Optional[float] = Field(0.7, description="采样温度")
    enable_optimization: Optional[bool] = Field(True, description="是否启用优化轮")


class ChineseToEnglishRequest(BaseModel):
    project_id: str = Field(..., description="项目ID")
    chapter_ids: List[int] = Field(..., description="章节ID列表")
    options: TranslationOptions = Field(default_factory=TranslationOptions, description="翻译参数")


class EnglishToMultilingualRequest(BaseModel):
    project_id: str = Field(..., description="项目ID")
    chapter_ids: List[int] = Field(..., description="章节ID列表")
    target_language: str = Field(..., description="目标语言代码")
    options: TranslationOptions = Field(default_factory=TranslationOptions, description="翻译参数")


class BatchMultilingualRequest(BaseModel):
    project_id: str = Field(..., description="项目ID")
    chapter_ids: List[int] = Field(..., description="章节ID列表")
    target_languages: List[str] = Field(..., description="目标语言列表")
    options: TranslationOptions = Field(default_factory=TranslationOptions, description="翻译参数")


class ExportTaskMetadata(BaseModel):
    target_languages: List[str] = Field(..., description="导出语言列表")
    output_dir: Optional[str] = Field("storage/exports", description="导出目录")


class ExportTaskRequest(BaseModel):
    project_id: str = Field(..., description="项目ID")
    metadata: ExportTaskMetadata = Field(..., description="导出参数")


async def _get_project(project_id: str) -> Optional[Project]:
    return await Project.get_or_none(id=project_id)


async def _ensure_no_active_task(
    project_id: str,
    task_type: TaskType,
    metadata_contains: Optional[Dict[str, object]] = None,
) -> bool:
    """当存在进行中的同类型任务时返回False"""
    query = Task.filter(
        project_id=project_id,
        task_type=task_type.value,
        status__in=[TaskStatus.PENDING.value, TaskStatus.PROCESSING.value],
    )
    if metadata_contains:
        query = query.filter(metadata__contains=metadata_contains)
    return not await query.exists()


async def _create_task(
    project_id: str,
    task_type: TaskType,
    metadata: Dict[str, object],
) -> Task:
    return await Task.create(
        project_id=project_id,
        task_type=task_type.value,
        status=TaskStatus.PENDING.value,
        progress=0,
        metadata=metadata,
    )


@router.post("/tasks/document/process")
async def trigger_document_process(payload: DocumentProcessRequest):
    project = await _get_project(payload.project_id)
    if not project:
        return error_response("PROJECT_NOT_FOUND", "项目不存在", status_code=status.HTTP_404_NOT_FOUND)

    if not await _ensure_no_active_task(payload.project_id, TaskType.DOCUMENT_PROCESSING):
        return error_response("TASK_ALREADY_RUNNING", "文档处理任务正在运行")

    if not project.document_file or not Path(project.document_file).exists():
        return error_response("FILE_NOT_FOUND", "原始文档不存在")

    task = await _create_task(payload.project_id, TaskType.DOCUMENT_PROCESSING, {"project_id": payload.project_id})
    celery_result = process_novel_document.delay(task.id)

    return success_response(
        data={
            "task_id": celery_result.id,
            "db_task_id": task.id,
            "project_id": payload.project_id,
            "message": "文档处理任务已启动",
        }
    )


@router.post("/tasks/knowledge/worldview")
async def trigger_worldview_extraction(payload: WorldviewTaskRequest):
    project = await _get_project(payload.project_id)
    if not project:
        return error_response("PROJECT_NOT_FOUND", "项目不存在", status_code=status.HTTP_404_NOT_FOUND)

    if not await _ensure_no_active_task(payload.project_id, TaskType.WORLDVIEW_EXTRACTION):
        return error_response("TASK_ALREADY_RUNNING", "世界观提取任务正在运行")

    metadata = {"project_id": payload.project_id, **payload.metadata.model_dump()}
    task = await _create_task(payload.project_id, TaskType.WORLDVIEW_EXTRACTION, metadata)
    celery_result = extract_worldview.delay(task.id)

    return success_response(
        data={
            "task_id": celery_result.id,
            "db_task_id": task.id,
            "project_id": payload.project_id,
            "message": "世界观提取任务已启动",
        }
    )


@router.post("/tasks/knowledge/chapters")
async def trigger_chapter_extraction(payload: ChapterExtractionRequest):
    project = await _get_project(payload.project_id)
    if not project:
        return error_response("PROJECT_NOT_FOUND", "项目不存在", status_code=status.HTTP_404_NOT_FOUND)

    if not await _ensure_no_active_task(payload.project_id, TaskType.CHAPTER_SUMMARY_AND_CHARACTERS_EXTRACTION):
        return error_response("TASK_ALREADY_RUNNING", "章节提取任务正在运行")

    metadata = {
        "project_id": payload.project_id,
        **payload.metadata.model_dump(exclude_none=True),
    }
    chapter_ids = metadata.get("chapter_ids") or []
    task = await _create_task(payload.project_id, TaskType.CHAPTER_SUMMARY_AND_CHARACTERS_EXTRACTION, metadata)
    celery_result = extract_chapters.delay(task.id)

    return success_response(
        data={
            "task_id": celery_result.id,
            "db_task_id": task.id,
            "project_id": payload.project_id,
            "chapter_count": len(chapter_ids) if chapter_ids else None,
            "message": "章节提取任务已启动",
        }
    )


def _build_translation_options(options: TranslationOptions) -> Dict[str, object]:
    data = options.model_dump()
    return {key: value for key, value in data.items() if value is not None}


@router.post("/tasks/translate/chinese-to-english")
async def trigger_chinese_to_english(payload: ChineseToEnglishRequest):
    if not payload.chapter_ids:
        return error_response("INVALID_CHAPTER_IDS", "章节ID列表不能为空")

    project = await _get_project(payload.project_id)
    if not project:
        return error_response("PROJECT_NOT_FOUND", "项目不存在", status_code=status.HTTP_404_NOT_FOUND)

    if project.status != ProjectStatus.KNOWLEDGE_APPROVED.value:
        return error_response("INVALID_PROJECT_STATUS", "项目状态不允许运行翻译任务")

    if not await _ensure_no_active_task(payload.project_id, TaskType.ENGLISH_TRANSLATION):
        return error_response("TASK_ALREADY_RUNNING", "翻译任务正在运行")

    options_dict = _build_translation_options(payload.options)
    metadata = {"project_id": payload.project_id, "chapter_ids": payload.chapter_ids, **options_dict}
    task = await _create_task(payload.project_id, TaskType.ENGLISH_TRANSLATION, metadata)

    celery_result = translate_chapter_to_english.delay(
        payload.project_id,
        payload.chapter_ids,
        options_dict,
        task.id,
    )

    return success_response(
        data={
            "task_id": celery_result.id,
            "db_task_id": task.id,
            "project_id": payload.project_id,
            "chapter_count": len(payload.chapter_ids),
            "message": f"中译英翻译任务已启动，将处理 {len(payload.chapter_ids)} 个章节",
        }
    )


def _allowed_status_for_multilingual(project: Project) -> List[str]:
    if project.source_language == "en":
        return [
            ProjectStatus.DOCUMENT_PROCESSED.value,
            ProjectStatus.EXTRACTING_KNOWLEDGE.value,
            ProjectStatus.KNOWLEDGE_EXTRACTED.value,
            ProjectStatus.KNOWLEDGE_APPROVED.value,
        ]
    return [ProjectStatus.KNOWLEDGE_APPROVED.value]


async def _start_multilingual_task(
    project: Project,
    chapter_ids: List[int],
    target_language: str,
    options: TranslationOptions,
) -> Dict[str, object]:
    options_dict = _build_translation_options(options)
    metadata = {
        "project_id": project.id,
        "chapter_ids": chapter_ids,
        "target_language": target_language,
        **options_dict,
    }

    task = await _create_task(project.id, TaskType.MULTILINGUAL_TRANSLATION, metadata)
    celery_result = translate_chapter_to_multilingual.delay(
        project.id,
        chapter_ids,
        target_language,
        options_dict,
        task.id,
    )

    return {
        "task_id": celery_result.id,
        "db_task_id": task.id,
        "project_id": project.id,
        "target_language": target_language,
        "chapter_count": len(chapter_ids),
        "message": "多语种翻译任务已启动",
    }


@router.post("/tasks/translate/english-to-multilingual")
async def trigger_english_to_multilingual(payload: EnglishToMultilingualRequest):
    if not payload.chapter_ids:
        return error_response("INVALID_CHAPTER_IDS", "章节ID列表不能为空")

    project = await _get_project(payload.project_id)
    if not project:
        return error_response("PROJECT_NOT_FOUND", "项目不存在", status_code=status.HTTP_404_NOT_FOUND)

    if project.status not in _allowed_status_for_multilingual(project):
        return error_response("INVALID_PROJECT_STATUS", "项目状态不允许运行多语种翻译")

    if not await _ensure_no_active_task(payload.project_id, TaskType.MULTILINGUAL_TRANSLATION, {"target_language": payload.target_language}):
        return error_response("TASK_ALREADY_RUNNING", f"{payload.target_language} 翻译任务正在运行")

    task_data = await _start_multilingual_task(project, payload.chapter_ids, payload.target_language, payload.options)
    return success_response(data=task_data)


@router.post("/tasks/translate/batch-multilingual")
async def trigger_batch_multilingual(payload: BatchMultilingualRequest):
    if not payload.target_languages:
        return error_response("UNSUPPORTED_LANGUAGE", "目标语言列表不能为空")

    project = await _get_project(payload.project_id)
    if not project:
        return error_response("PROJECT_NOT_FOUND", "项目不存在", status_code=status.HTTP_404_NOT_FOUND)

    if project.status not in _allowed_status_for_multilingual(project):
        return error_response("INVALID_PROJECT_STATUS", "项目状态不允许运行多语种翻译")

    started_tasks: List[Dict[str, object]] = []
    for language in payload.target_languages:
        # 跳过已经存在的同语言任务
        if not await _ensure_no_active_task(project.id, TaskType.MULTILINGUAL_TRANSLATION, {"target_language": language}):
            started_tasks.append({
                "target_language": language,
                "error": "TASK_ALREADY_RUNNING",
            })
            continue

        task_info = await _start_multilingual_task(project, payload.chapter_ids, language, payload.options)
        started_tasks.append(task_info)

    return success_response(data={"tasks": started_tasks}, message="批量多语种翻译任务已启动")


@router.post("/tasks/export/translations")
async def trigger_export_translations(payload: ExportTaskRequest):
    project = await _get_project(payload.project_id)
    if not project:
        return error_response("PROJECT_NOT_FOUND", "项目不存在", status_code=status.HTTP_404_NOT_FOUND)

    if not payload.metadata.target_languages:
        return error_response("UNSUPPORTED_LANGUAGE", "目标语言列表不能为空")

    if not await _ensure_no_active_task(payload.project_id, TaskType.DOCUMENT_EXPORT):
        return error_response("TASK_ALREADY_RUNNING", "导出任务正在运行")

    metadata = {"project_id": payload.project_id, **payload.metadata.model_dump()}
    task = await _create_task(payload.project_id, TaskType.DOCUMENT_EXPORT, metadata)
    celery_result = export_translations_to_word.delay(task.id)

    return success_response(
        data={
            "task_id": celery_result.id,
            "db_task_id": task.id,
            "project_id": payload.project_id,
            "target_languages": payload.metadata.target_languages,
            "message": "导出任务已启动",
        }
    )
