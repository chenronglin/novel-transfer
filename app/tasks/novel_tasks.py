"""
小说翻译相关的 Celery 任务实现
包含文档处理、知识库提取、翻译等具体业务任务
"""

from typing import Dict, Any, List, Optional
import logging
import asyncio
from functools import wraps
from tortoise import Tortoise
from app.config import settings
from app.core.worldview_extraction import extract_worldview_core

from .base_task import NovelProcessingTask
from .celery_app import celery_app

logger = logging.getLogger(__name__)


def with_db_connection(func):
    """
    装饰器：为异步函数提供数据库连接管理
    注意：此装饰器应该放在 @celery_async_task 下面（先应用）

    重要：此装饰器负责整个任务的数据库连接生命周期，
    任务内部的 update_progress 调用会复用这个连接，不会创建新连接。
    """

    @wraps(func)
    async def wrapper(*args, **kwargs):
        # 注意：args[0] 是 self（任务实例），args[1] 开始才是实际参数
        # 初始化数据库连接（整个任务共享）
        await Tortoise.init(db_url=settings.database_url, modules={"models": ["app.models"]})
        logger.debug(f"Tortoise-ORM 初始化完成，开始执行任务: {func.__name__}")
        try:
            return await func(*args, **kwargs)
        finally:
            # 关闭数据库连接（任务完成后）
            await Tortoise.close_connections()
            logger.debug(f"Tortoise-ORM shutdown，任务执行完成: {func.__name__}")

    return wrapper


def celery_async_task(task_func):
    """
    装饰器：将异步函数包装为Celery同步任务
    兼容已有事件循环的情况
    """

    @wraps(task_func)
    def wrapper(self, *args, **kwargs):
        # 确保设置 db_task_id，便于生命周期方法使用
        if args and len(args) > 0 and hasattr(self, "__dict__"):
            self.db_task_id = args[0]  # 第一个参数是数据库任务ID

        # 检查是否已有运行中的事件循环（这是异常情况）
        try:
            asyncio.get_running_loop()
            # 如果执行到这里，说明有运行中的事件循环，不能使用 asyncio.run()
            logger.error("检测到正在运行的事件循环，这可能导致任务卡住")
            raise RuntimeError("不能在已运行的事件循环中使用 asyncio.run()")
        except RuntimeError:
            # 没有运行的事件循环，这是正常情况，继续执行
            pass

        # 执行异步任务
        return asyncio.run(task_func(self, *args, **kwargs))

    return wrapper


# ============== 文档处理任务 ==============


@celery_app.task(
    bind=True,
    base=NovelProcessingTask,
    name="app.tasks.novel_tasks.process_novel_document",
)
@celery_async_task
@with_db_connection
async def process_novel_document(self, db_task_id: int) -> Dict[str, Any]:
    """
    处理小说文档，解析并分割成章节

    Args:
        db_task_id: 数据库任务ID

    Returns:
        Dict: 处理结果
    """
    from app.models import Task
    from app.core.document_processor import process_document

    logger.info(f"开始文档处理，任务ID: {db_task_id}")

    try:
        # 获取任务信息
        task = await Task.get(id=db_task_id)
        project_id = task.metadata.get("project_id")

        if not project_id:
            raise ValueError("任务元数据中缺少project_id")

        self.update_progress(10, "开始文档处理...")

        # 使用 document_processor 的 process_document 函数
        result = await process_document(project_id)

        self.update_progress(100, "文档处理完成")

        # 返回处理结果
        return {
            "success": True,
            "message": "文档处理完成",
            "project_id": project_id,
            "chapters_count": result.get("chapters_detected", 0),
            "total_words": result.get("total_words", 0),
            "average_chapter_length": result.get("average_chapter_length", 0),
        }

    except Exception as e:
        logger.error(f"文档处理失败: {str(e)}")
        raise


# ============== 知识库提取任务 ==============


@celery_app.task(
    bind=True,
    base=NovelProcessingTask,
    name="app.tasks.novel_tasks.extract_worldview",
)
@celery_async_task
@with_db_connection
async def extract_worldview(self, db_task_id: int) -> Dict[str, Any]:
    """
    单独提取世界观信息

    Args:
        db_task_id: 数据库任务ID

    Returns:
        Dict: 提取结果
    """
    from app.models import Task

    logger.info(f"开始世界观提取，任务ID: {db_task_id}")

    try:
        # 获取任务信息
        task = await Task.get(id=db_task_id)
        project_id = task.metadata.get("project_id")
        ai_model = task.metadata.get("ai_model", "gpt-5-mini")
        temperature = task.metadata.get("temperature", 0.3)
        force_re_extract = task.metadata.get("force_re_extract", False)
        cache_enabled = task.metadata.get("cache_enabled", True)

        if not project_id:
            raise ValueError("任务元数据中缺少project_id")

        async def progress_callback(progress: float, message: str) -> None:
            # Celery更新方法是同步的，包装成兼容异步的回调
            self.update_progress(progress, message)

        # 调用核心世界观提取功能
        result = await extract_worldview_core(
            project_id=project_id,
            ai_model=ai_model,
            temperature=temperature,
            force_re_extract=force_re_extract,
            cache_enabled=cache_enabled,
            progress_callback=progress_callback,
        )

        return {
            "success": True,
            "message": "世界观提取完成",
            "project_id": project_id,
            "extraction_result": result,
        }

    except Exception as e:
        logger.error(f"世界观提取失败: {str(e)}")
        raise


@celery_app.task(
    bind=True,
    base=NovelProcessingTask,
    name="app.tasks.novel_tasks.extract_chapters",
)
@celery_async_task
@with_db_connection
async def extract_chapters(self, db_task_id: int) -> Dict[str, Any]:
    """
    提取章节摘要和角色、术语信息

    Args:
        db_task_id: 数据库任务ID

    Returns:
        Dict: 提取结果
    """
    from app.models import Task
    from app.core.chapter_extraction import chapter_extraction_core

    logger.info(f"开始章节摘要和角色术语提取，任务ID: {db_task_id}")

    try:
        # 获取任务信息
        task = await Task.get(id=db_task_id)
        project_id = task.metadata.get("project_id")
        ai_model = task.metadata.get("ai_model", "gpt-5-mini")
        temperature = task.metadata.get("temperature", 0.3)
        force_re_extract = task.metadata.get("force_re_extract", False)
        cache_enabled = task.metadata.get("cache_enabled", True)
        chapter_ids = task.metadata.get("chapter_ids")

        if not project_id:
            raise ValueError("任务元数据中缺少project_id")

        # 调用核心章节提取功能
        async def progress_callback(progress: float, message: str) -> None:
            self.update_progress(progress, message)

        result = await chapter_extraction_core(
            project_id=project_id,
            limit_chapters=None,
            chapter_ids=chapter_ids,
            ai_model=ai_model,
            temperature=temperature,
            force_re_extract=force_re_extract,
            cache_enabled=cache_enabled,
            progress_callback=progress_callback,
        )

        # 返回处理结果
        return {
            "success": True,
            "message": "章节摘要和角色提取完成",
            "project_id": project_id,
            "processed_chapters": result.get("processed_chapters", 0),
            "extracted_characters": result.get("extracted_characters", 0),
            "extracted_terminologies": result.get("extracted_terminologies", 0),
            "extraction_result": result,
        }

    except Exception as e:
        logger.error(f"章节提取失败: {str(e)}")
        raise


# ============== 翻译任务 ==============


@celery_app.task(
    bind=True,
    base=NovelProcessingTask,
    name="app.tasks.novel_tasks.translate_chapter_to_english",
)
@celery_async_task
@with_db_connection
async def translate_chapter_to_english(
    self,
    project_id: str,
    chapter_ids: List[str],
    options: Dict[str, Any],
    db_task_id: Optional[int] = None,
) -> Dict[str, Any]:
    """
    将章节翻译为英文

    Args:
        project_id: 项目ID
        chapter_ids: 章节ID列表
        options: 翻译选项

    Returns:
        Dict: 翻译结果
    """
    from app.core.chinese_to_english_translator import translator
    from app.models import Task, Project, Chapter
    from app.models.enums import ProjectStatus, TaskType, TaskStatus

    logger.info(f"开始中文到英文翻译，项目ID: {project_id}")

    if db_task_id is not None:
        db_task = await Task.get(id=db_task_id)
        self.db_task_id = db_task.id
        # 合并最新的任务参数
        db_task.metadata = {
            **(db_task.metadata or {}),
            "project_id": project_id,
            "chapter_ids": chapter_ids,
            "ai_model": options.get("ai_model", "gpt-5-mini"),
            "temperature": options.get("temperature", 0.7),
            "enable_optimization": options.get("enable_optimization", True),
        }
        db_task.status = TaskStatus.PENDING.value
        db_task.progress = 0.0
        await db_task.save()
    else:
        db_task = await Task.create(
            project_id=project_id,
            task_type=TaskType.ENGLISH_TRANSLATION.value,
            status=TaskStatus.PENDING.value,
            progress=0.0,
            metadata={
                "project_id": project_id,
                "chapter_ids": chapter_ids,
                "ai_model": options.get("ai_model", "gpt-5-mini"),
                "temperature": options.get("temperature", 0.7),
                "enable_optimization": options.get("enable_optimization", True),
            },
        )
        self.db_task_id = db_task.id

    # 获取任务参数
    ai_model = options.get("ai_model", "gpt-5-mini")
    temperature = options.get("temperature", 0.7)  # 翻译任务默认使用较高温度
    enable_optimization = options.get("enable_optimization", True)

    if not project_id:
        raise ValueError("缺少project_id参数")

    if not chapter_ids:
        raise ValueError("缺少chapter_ids参数")

    # 确保章节ID列表不为空
    if not isinstance(chapter_ids, list) or len(chapter_ids) == 0:
        raise ValueError("chapter_ids必须是非空列表")

    # 验证项目存在
    try:
        project = await Project.get(id=project_id)
    except Exception:
        raise ValueError(f"项目 {project_id} 不存在")

    # 验证项目状态 - 必须是知识库已审核通过
    if project.status != ProjectStatus.KNOWLEDGE_APPROVED.value:
        raise ValueError(f"项目状态为 {project.status}，只有知识库审核通过后才能启动翻译")

    # 验证章节存在并检查内容
    chapters = []
    for chapter_id in chapter_ids:
        try:
            chapter = await Chapter.get(id=chapter_id, project_id=project_id)
            if not chapter.original_text or not chapter.original_text.strip():
                raise ValueError(f"章节 {chapter_id} 内容为空，无法翻译")
            chapters.append(chapter)
        except Exception:
            raise ValueError(f"项目 {project_id} 中不存在章节 {chapter_id}")

    # 更新进度：开始翻译准备
    total_chapters = len(chapters)
    self.update_progress(10, f"正在准备翻译 {total_chapters} 个章节...")

    # 存储翻译结果
    translation_results = []
    successful_chapters = []
    failed_chapters = []

    try:
        # 批量翻译处理，按章节顺序处理
        for index, chapter in enumerate(chapters):
            chapter_progress_base = 10 + (index * 80 // total_chapters)  # 分配80%进度给翻译

            self.update_progress(
                chapter_progress_base,
                f"正在翻译第 {chapter.chapter_number} 章 ({index + 1}/{total_chapters})...",
            )

            # 定义备用模型（当主模型失败时使用）
            fallback_model = "x-ai/grok-4"
            translation_result = None
            used_model = ai_model  # 记录实际使用的模型

            # 获取原文长度，用于质量检查
            original_length = len(chapter.original_text or "")
            min_valid_length = int(original_length * 0.1)  # 最小有效长度为原文的10%

            # 定义翻译质量检查函数
            def is_translation_valid(result: Dict[str, Any]) -> tuple[bool, str]:
                """检查翻译质量是否合格

                Returns:
                    (is_valid, error_message): 是否合格和错误信息
                """
                if not result:
                    return False, "翻译结果为空"

                final_text = result.get("final_translation", "")
                if not final_text or not final_text.strip():
                    return False, "翻译内容为空"

                translation_length = len(final_text.strip())
                if translation_length < min_valid_length:
                    return False, f"翻译内容过短（{translation_length}字符 < {min_valid_length}字符，原文{original_length}字符的10%）"

                return True, ""

            primary_error = None  # 记录主模型的错误

            try:
                # 第一次尝试：使用主模型翻译
                translation_result = await translator.translate_chapter(
                    project_id=project_id,
                    chapter_number=chapter.chapter_number,
                    ai_model=ai_model,
                    temperature=temperature,
                    enable_optimization=enable_optimization,
                )

                # 检查翻译质量
                is_valid, error_msg = is_translation_valid(translation_result)
                if not is_valid:
                    # 翻译质量不合格，触发重试
                    raise ValueError(f"翻译质量检查失败: {error_msg}")

                # 翻译质量合格，记录成功
                chapter_result = {
                    "chapter_id": chapter.id,
                    "chapter_number": chapter.chapter_number,
                    "success": True,
                    "translation_result": translation_result,
                    "used_model": used_model,  # 记录使用的模型
                }
                translation_results.append(chapter_result)
                successful_chapters.append(chapter.chapter_number)

                logger.info(f"章节 {chapter.chapter_number} 翻译完成，使用模型: {used_model}")

            except Exception as chapter_error:
                primary_error = str(chapter_error)
                logger.error(f"章节 {chapter.chapter_number} 使用模型 {ai_model} 翻译失败: {primary_error}")

                # 第二次尝试：使用备用模型重试
                try:
                    logger.info(f"章节 {chapter.chapter_number} 切换到备用模型 {fallback_model} 重试...")
                    self.update_progress(
                        chapter_progress_base,
                        f"正在用备用模型重试第 {chapter.chapter_number} 章 ({index + 1}/{total_chapters})...",
                    )

                    translation_result = await translator.translate_chapter(
                        project_id=project_id,
                        chapter_number=chapter.chapter_number,
                        ai_model=fallback_model,
                        temperature=temperature,
                        enable_optimization=enable_optimization,
                    )

                    # 检查备用模型的翻译质量
                    is_valid, error_msg = is_translation_valid(translation_result)
                    if not is_valid:
                        # 备用模型翻译质量也不合格
                        raise ValueError(f"翻译质量检查失败: {error_msg}")

                    used_model = fallback_model

                    # 备用模型翻译成功且质量合格
                    chapter_result = {
                        "chapter_id": chapter.id,
                        "chapter_number": chapter.chapter_number,
                        "success": True,
                        "translation_result": translation_result,
                        "used_model": used_model,
                        "fallback_used": True,  # 标记使用了备用模型
                        "original_error": primary_error,  # 记录原始错误
                    }
                    translation_results.append(chapter_result)
                    successful_chapters.append(chapter.chapter_number)

                    logger.info(f"章节 {chapter.chapter_number} 使用备用模型 {fallback_model} 翻译成功")

                except Exception as fallback_error:
                    # 备用模型也失败了，最终标记为失败
                    logger.error(f"章节 {chapter.chapter_number} 使用备用模型 {fallback_model} 也失败: {str(fallback_error)}")

                    # 记录最终失败的翻译
                    chapter_result = {
                        "chapter_id": chapter.id,
                        "chapter_number": chapter.chapter_number,
                        "success": False,
                        "error": f"主模型({ai_model})失败: {primary_error}; 备用模型({fallback_model})失败: {str(fallback_error)}",
                        "primary_error": primary_error,
                        "fallback_error": str(fallback_error),
                    }
                    translation_results.append(chapter_result)
                    failed_chapters.append(chapter.chapter_number)

        # 更新最终进度
        self.update_progress(95, "正在汇总翻译结果...")
        self.update_progress(100, f"批量翻译完成，成功: {len(successful_chapters)}/{total_chapters}")

        # 使用事务检查并更新项目状态，避免并发冲突
        from tortoise.transactions import in_transaction

        async with in_transaction() as conn:
            # 重新获取项目（使用事务连接）
            project = await Project.get(id=project_id, using_db=conn)
            if project.chapter_count and project.chapter_count > 0:
                # 统计已翻译的章节数量
                from app.models import Translation

                # 统计已翻译的不重复章节数量（使用事务连接）
                translated_chapter_ids = await Translation.filter(
                    chapter__project_id=project_id,
                    target_language="en",
                    status="completed",
                ).using_db(conn).values_list("chapter_id", flat=True)
                translated_chapters_count = len(set(translated_chapter_ids))

                if translated_chapters_count >= project.chapter_count:
                    project.status = ProjectStatus.CLOSED.value
                    await project.save(using_db=conn)
                    logger.info(f"项目 {project_id} 所有英文章节已翻译完成，状态更新为 CLOSED")

        # 计算统计信息
        total_words = sum(len(result["translation_result"].get("final_translation", "")) for result in translation_results if result["success"])

        # 返回批量处理结果
        return {
            "success": len(failed_chapters) == 0,
            "message": f"批量翻译完成，成功: {len(successful_chapters)}/{total_chapters}",
            "project_id": project_id,
            "target_language": "en",
            "batch_summary": {
                "total_chapters": total_chapters,
                "successful_count": len(successful_chapters),
                "failed_count": len(failed_chapters),
                "success_rate": round((len(successful_chapters) / total_chapters * 100), 2),
            },
            "successful_chapters": successful_chapters,
            "failed_chapters": failed_chapters,
            "total_words": total_words,
        }

    except Exception as e:
        logger.error(f"英文翻译失败: {str(e)}")
        raise


@celery_app.task(
    bind=True,
    base=NovelProcessingTask,
    name="app.tasks.novel_tasks.translate_chapter_to_multilingual",
)
@celery_async_task
@with_db_connection
async def translate_chapter_to_multilingual(
    self,
    project_id: str,
    chapter_ids: List[str],
    target_language: str,
    options: Dict[str, Any],
    db_task_id: Optional[int] = None,
) -> Dict[str, Any]:
    """
    将英文翻译为小语种语言

    Args:
        project_id: 项目ID
        chapter_ids: 章节ID列表
        target_language: 目标语言
        options: 翻译选项

    Returns:
        Dict: 翻译结果
    """
    from app.core.english_to_multilingual_translator import translator
    from app.models import Task, Project, Chapter
    from app.models.enums import ProjectStatus, TaskType, TaskStatus

    logger.info(f"开始英文到小语种语言翻译，项目ID: {project_id}")

    if db_task_id is not None:
        db_task = await Task.get(id=db_task_id)
        self.db_task_id = db_task.id
        db_task.metadata = {
            **(db_task.metadata or {}),
            "project_id": project_id,
            "chapter_ids": chapter_ids,
            "target_language": target_language,
            "ai_model": options.get("ai_model", "gpt-5-mini"),
            "temperature": options.get("temperature", 0.7),
            "enable_optimization": options.get("enable_optimization", True),
        }
        db_task.status = TaskStatus.PENDING.value
        db_task.progress = 0.0
        await db_task.save()
    else:
        db_task = await Task.create(
            project_id=project_id,
            task_type=TaskType.MULTILINGUAL_TRANSLATION.value,
            status=TaskStatus.PENDING.value,
            progress=0.0,
            metadata={
                "project_id": project_id,
                "chapter_ids": chapter_ids,
                "target_language": target_language,
                "ai_model": options.get("ai_model", "gpt-5-mini"),
                "temperature": options.get("temperature", 0.7),
                "enable_optimization": options.get("enable_optimization", True),
            },
        )
        self.db_task_id = db_task.id

    # 获取任务参数
    ai_model = options.get("ai_model", "gpt-5-mini")
    temperature = options.get("temperature", 0.7)  # 翻译任务默认使用较高温度
    enable_optimization = options.get("enable_optimization", True)

    if not project_id:
        raise ValueError("缺少project_id参数")

    if not chapter_ids:
        raise ValueError("缺少chapter_ids参数")

    if not target_language:
        raise ValueError("缺少target_language参数")

    # 确保章节ID列表不为空
    if not isinstance(chapter_ids, list) or len(chapter_ids) == 0:
        raise ValueError("chapter_ids必须是非空列表")

    # 验证项目存在
    try:
        project = await Project.get(id=project_id)
    except Exception:
        raise ValueError(f"项目 {project_id} 不存在")

    # # 验证项目状态 - 根据源语言调整要求
    # is_english_source = (project.source_language or "").lower() == "en"

    # if is_english_source:
    #     allowed_status = {
    #         ProjectStatus.DOCUMENT_PROCESSED.value,
    #         ProjectStatus.EXTRACTING_KNOWLEDGE.value,
    #         ProjectStatus.KNOWLEDGE_EXTRACTED.value,
    #         ProjectStatus.KNOWLEDGE_APPROVED.value,
    #     }
    #     if project.status not in allowed_status:
    #         raise ValueError(f"项目状态为 {project.status}，英文项目需要文档处理完成后才能启动翻译")
    # else:
    #     if project.status != ProjectStatus.KNOWLEDGE_APPROVED.value:
    #         raise ValueError(f"项目状态为 {project.status}，中文项目需要知识库审核通过后才能启动翻译")

    # 验证章节存在并准备英文文本
    chapters_with_english = []
    for chapter_id in chapter_ids:
        try:
            # 确保章节ID是整数类型
            if isinstance(chapter_id, str):
                chapter_id = int(chapter_id)

            chapter = await Chapter.get(id=chapter_id, project_id=project_id)

            # 对于英文项目，直接使用 original_text 作为英文源文本
            english_text = chapter.original_text
            if not english_text or not english_text.strip():
                raise ValueError(f"章节 {chapter_id} 的英文内容为空，无法进行多语言翻译")

            chapters_with_english.append({"chapter": chapter, "english_text": english_text})

        except ValueError as ve:
            if "英文内容为空" in str(ve):
                raise ve
            elif "invalid literal for int()" in str(ve):
                raise ValueError(f"无效的章节ID格式: {chapter_id}")
            else:
                raise ValueError(f"项目 {project_id} 中不存在章节 {chapter_id}")
        except Exception:
            raise ValueError(f"项目 {project_id} 中不存在章节 {chapter_id}")

    # 验证目标语言
    supported_languages = {"de", "fr", "it", "es", "pt"}
    if target_language not in supported_languages:
        raise ValueError(f"不支持的目标语言：{target_language}，支持的语言：{sorted(list(supported_languages))}")

    # 更新进度：开始翻译准备
    total_chapters = len(chapters_with_english)
    total_tasks = total_chapters  # 总任务数 = 章节数 (只有一种语言)

    self.update_progress(10, f"正在准备 {total_chapters} 个章节到 {target_language} 的翻译...")

    # 存储翻译结果
    batch_translation_results = []
    batch_successful_translations = []
    batch_failed_translations = []

    # 语言名称映射
    language_names = {
        "de": "德语",
        "fr": "法语",
        "it": "意大利语",
        "es": "西班牙语",
        "pt": "葡萄牙语",
    }
    language_name = language_names.get(target_language, target_language)

    try:
        # 按章节遍历，翻译目标语言
        for chapter_index, chapter_data in enumerate(chapters_with_english):
            chapter = chapter_data["chapter"]
            english_text = chapter_data["english_text"]

            chapter_result = {
                "chapter_id": chapter.id,
                "chapter_number": chapter.chapter_number,
                "translation": {},
            }

            current_progress = 15 + (chapter_index * 75 // total_chapters)  # 分配75%进度给翻译任务

            self.update_progress(
                current_progress,
                f"正在翻译章节 {chapter.chapter_number} 到{language_name}... ({chapter_index + 1}/{total_chapters})",
            )

            # 定义备用模型（当主模型失败时使用）
            fallback_model = "x-ai/grok-4"
            translation_result = None
            used_model = ai_model  # 记录实际使用的模型

            # 获取原文长度，用于质量检查
            original_length = len(english_text or "")
            min_valid_length = int(original_length * 0.1)  # 最小有效长度为原文的10%

            # 定义翻译质量检查函数
            def is_translation_valid(result: Dict[str, Any]) -> tuple[bool, str]:
                """检查翻译质量是否合格

                Returns:
                    (is_valid, error_message): 是否合格和错误信息
                """
                if not result:
                    return False, "翻译结果为空"

                final_text = result.get("final_translation", "")
                if not final_text or not final_text.strip():
                    return False, "翻译内容为空"

                translation_length = len(final_text.strip())
                if translation_length < min_valid_length:
                    return False, f"翻译内容过短（{translation_length}字符 < {min_valid_length}字符，原文{original_length}字符的10%）"

                return True, ""

            primary_error = None  # 记录主模型的错误

            try:
                # 第一次尝试：使用主模型翻译
                translation_result = await translator.translate_chapter(
                    project_id=project_id,
                    chapter_number=chapter.chapter_number,
                    target_language=target_language,
                    ai_model=ai_model,
                    temperature=temperature,
                    enable_optimization=enable_optimization,
                )

                # 检查翻译质量
                is_valid, error_msg = is_translation_valid(translation_result)
                if not is_valid:
                    # 翻译质量不合格，触发重试
                    raise ValueError(f"翻译质量检查失败: {error_msg}")

                # 统计翻译信息
                final_translation = translation_result.get("final_translation", "")
                has_optimization = "optimized_translation" in translation_result

                chapter_result["translation"] = {
                    "success": True,
                    "language": target_language,
                    "language_name": language_name,
                    "final_translation": final_translation,
                    "used_model": used_model,  # 记录使用的模型
                    "translation_stages": {
                        "first_round": bool(translation_result.get("first_translation")),
                        "optimization": has_optimization,
                    },
                    "text_statistics": {
                        "source_length": len(english_text),
                        "target_length": len(final_translation),
                        "length_ratio": (round(len(final_translation) / len(english_text), 2) if len(english_text) > 0 else 0),
                    },
                }

                batch_successful_translations.append(
                    {
                        "chapter_id": chapter.id,
                        "chapter_number": chapter.chapter_number,
                        "language": target_language,
                        "language_name": language_name,
                        "translation_length": len(final_translation),
                        "used_model": used_model,
                    }
                )

                logger.info(f"章节 {chapter.chapter_number} 翻译到{language_name}成功，长度: {len(final_translation)}，使用模型: {used_model}")

            except Exception as translation_error:
                primary_error = str(translation_error)
                logger.error(f"章节 {chapter.chapter_number} 使用模型 {ai_model} 翻译到{language_name}失败: {primary_error}")

                # 第二次尝试：使用备用模型重试
                try:
                    logger.info(f"章节 {chapter.chapter_number} 切换到备用模型 {fallback_model} 重试...")
                    self.update_progress(
                        current_progress,
                        f"正在用备用模型重试章节 {chapter.chapter_number} 到{language_name}... ({chapter_index + 1}/{total_chapters})",
                    )

                    translation_result = await translator.translate_chapter(
                        project_id=project_id,
                        chapter_number=chapter.chapter_number,
                        target_language=target_language,
                        ai_model=fallback_model,
                        temperature=temperature,
                        enable_optimization=enable_optimization,
                    )

                    # 检查备用模型的翻译质量
                    is_valid, error_msg = is_translation_valid(translation_result)
                    if not is_valid:
                        # 备用模型翻译质量也不合格
                        raise ValueError(f"翻译质量检查失败: {error_msg}")

                    used_model = fallback_model

                    # 备用模型翻译成功且质量合格
                    final_translation = translation_result.get("final_translation", "")
                    has_optimization = "optimized_translation" in translation_result

                    chapter_result["translation"] = {
                        "success": True,
                        "language": target_language,
                        "language_name": language_name,
                        "final_translation": final_translation,
                        "used_model": used_model,
                        "fallback_used": True,  # 标记使用了备用模型
                        "original_error": primary_error,  # 记录原始错误
                        "translation_stages": {
                            "first_round": bool(translation_result.get("first_translation")),
                            "optimization": has_optimization,
                        },
                        "text_statistics": {
                            "source_length": len(english_text),
                            "target_length": len(final_translation),
                            "length_ratio": (round(len(final_translation) / len(english_text), 2) if len(english_text) > 0 else 0),
                        },
                    }

                    batch_successful_translations.append(
                        {
                            "chapter_id": chapter.id,
                            "chapter_number": chapter.chapter_number,
                            "language": target_language,
                            "language_name": language_name,
                            "translation_length": len(final_translation),
                            "used_model": used_model,
                            "fallback_used": True,
                        }
                    )

                    logger.info(f"章节 {chapter.chapter_number} 使用备用模型 {fallback_model} 翻译到{language_name}成功，长度: {len(final_translation)}")

                except Exception as fallback_error:
                    # 备用模型也失败了，最终标记为失败
                    logger.error(f"章节 {chapter.chapter_number} 使用备用模型 {fallback_model} 翻译到{language_name}也失败: {str(fallback_error)}")

                    chapter_result["translation"] = {
                        "success": False,
                        "language": target_language,
                        "language_name": language_name,
                        "error": f"主模型({ai_model})失败: {primary_error}; 备用模型({fallback_model})失败: {str(fallback_error)}",
                        "primary_error": primary_error,
                        "fallback_error": str(fallback_error),
                    }

                    batch_failed_translations.append(
                        {
                            "chapter_id": chapter.id,
                            "chapter_number": chapter.chapter_number,
                            "language": target_language,
                            "language_name": language_name,
                            "error": f"主模型({ai_model})失败: {primary_error}; 备用模型({fallback_model})失败: {str(fallback_error)}",
                        }
                    )

            # 将当前章节的翻译结果添加到批量结果中
            batch_translation_results.append(chapter_result)

        # 更新最终进度
        self.update_progress(95, "正在汇总翻译结果...")
        self.update_progress(
            100,
            f"单语种翻译完成，成功: {len(batch_successful_translations)}/{total_tasks}",
        )

        # 使用事务检查并更新项目状态，避免并发冲突
        from tortoise.transactions import in_transaction

        async with in_transaction() as conn:
            # 重新获取项目（使用事务连接）
            project = await Project.get(id=project_id, using_db=conn)
            if project.chapter_count and project.chapter_count > 0:
                # 统计已翻译的章节数量
                from app.models import Translation

                # 统计已翻译的不重复章节数量（使用事务连接）
                translated_chapter_ids = await Translation.filter(
                    chapter__project_id=project_id,
                    target_language=target_language,
                    status="completed",
                ).using_db(conn).values_list("chapter_id", flat=True)
                translated_chapters_count = len(set(translated_chapter_ids))

                if translated_chapters_count >= project.chapter_count:
                    project.status = ProjectStatus.CLOSED.value
                    await project.save(using_db=conn)
                    logger.info(f"项目 {project_id} 所有 {target_language} 章节已翻译完成，状态更新为 CLOSED")

        # 计算成功率
        success_rate = (len(batch_successful_translations) / total_tasks * 100) if total_tasks > 0 else 0

        # 返回处理结果
        return {
            "success": len(batch_failed_translations) == 0,
            "message": f"单语种翻译完成，成功: {len(batch_successful_translations)}/{total_tasks}",
            "project_id": project_id,
            "source_language": "en",
            "target_language": target_language,
            "batch_summary": {
                "total_chapters": total_chapters,
                "total_tasks": total_tasks,
                "successful_count": len(batch_successful_translations),
                "failed_count": len(batch_failed_translations),
                "success_rate": round(success_rate, 2),
            },
            "successful_translations": batch_successful_translations,
            "failed_translations": batch_failed_translations,
            "translation_options": {
                "ai_model": ai_model,
                "enable_optimization": enable_optimization,
            },
        }

    except Exception as e:
        logger.error(f"单语种翻译失败: {str(e)}")
        raise


# ============== 导出任务 ==============


@celery_app.task(
    bind=True,
    base=NovelProcessingTask,
    name="app.tasks.novel_tasks.export_translations_to_word",
)
@celery_async_task
@with_db_connection
async def export_translations_to_word(self, db_task_id: int) -> Dict[str, Any]:
    """
    导出翻译结果为 Word 文档

    Args:
        db_task_id: 数据库任务ID

    Returns:
        Dict: 导出结果
    """
    from app.models import Task
    from app.core.document_exporter import DocumentExporter

    logger.info(f"开始导出Word文档，任务ID: {db_task_id}")

    try:
        # 获取任务信息
        task = await Task.get(id=db_task_id)
        project_id = task.metadata.get("project_id")
        target_languages = task.metadata.get("target_languages", ["en"])
        output_dir = task.metadata.get("output_dir", "storage/exports")

        if not project_id:
            raise ValueError("任务元数据中缺少project_id")

        self.update_progress(10, "正在初始化导出器...")

        # 初始化文档导出器
        exporter = DocumentExporter()
        export_results = []
        successful_exports = []
        failed_exports = []

        self.update_progress(20, "正在收集翻译数据...")

        # 为每种语言导出文档
        for i, language in enumerate(target_languages):
            try:
                progress = 20 + (i * 60 // len(target_languages))
                self.update_progress(progress, f"正在导出 {language.upper()} 版本...")

                # 调用核心导出功能
                result = await exporter.export_project_translation(
                    project_id=project_id,
                    target_language=language,
                    output_dir=output_dir,
                )

                if result.success:
                    successful_exports.append(
                        {
                            "language": language,
                            "file_path": result.output_path,
                            "chapters": result.translated_chapters,
                            "file_size": result.metadata.get("file_size", 0),
                        }
                    )
                    logger.info(f"{language.upper()} 版本导出成功: {result.output_path}")
                else:
                    failed_exports.append({"language": language, "error": result.error_message})
                    logger.error(f"{language.upper()} 版本导出失败: {result.error_message}")

                export_results.append(result)

            except Exception as e:
                failed_exports.append({"language": language, "error": str(e)})
                logger.error(f"{language.upper()} 版本导出异常: {str(e)}")

        self.update_progress(90, "正在汇总导出结果...")
        self.update_progress(
            100,
            f"Word文档导出完成，成功: {len(successful_exports)}/{len(target_languages)}",
        )

        return {
            "success": len(failed_exports) == 0,
            "message": f"Word文档导出完成，成功: {len(successful_exports)}/{len(target_languages)}",
            "project_id": project_id,
            "export_summary": {
                "total_languages": len(target_languages),
                "successful_count": len(successful_exports),
                "failed_count": len(failed_exports),
            },
            "successful_exports": successful_exports,
            "failed_exports": failed_exports,
        }

    except Exception as e:
        logger.error(f"Word文档导出失败: {str(e)}")
        raise


# ============== 便利函数封装 ==============


def knowledge_tasks_extract_worldview(project_id: str, options: Dict[str, Any]) -> str:
    """
    便利函数：启动世界观提取任务

    Args:
        project_id: 项目ID
        options: 任务选项

    Returns:
        str: Celery任务ID
    """
    from app.models import Task
    from app.models.enums import TaskType, TaskStatus
    import asyncio

    async def create_task():
        # 创建数据库任务记录
        task = await Task.create(
            project_id=project_id,
            task_type=TaskType.WORLDVIEW_EXTRACTION.value,
            status=TaskStatus.PENDING.value,
            progress=0.0,
            metadata={
                "project_id": project_id,
                "ai_model": options.get("ai_model", "gpt-5-mini"),
                "temperature": options.get("temperature", 0.3),
                "force_re_extract": options.get("force_re_extract", False),
                "cache_enabled": options.get("cache_enabled", True),
            },
        )
        return task.id

    # 同步运行创建任务
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        db_task_id = loop.run_until_complete(create_task())
    finally:
        loop.close()

    # 启动Celery任务
    celery_result = extract_worldview.delay(db_task_id)
    return celery_result.id


def knowledge_tasks_extract_chapter_summary(project_id: str, options: Dict[str, Any]) -> str:
    """
    便利函数：启动章节摘要和角色提取任务

    Args:
        project_id: 项目ID
        options: 任务选项

    Returns:
        str: Celery任务ID
    """
    from app.models import Task
    from app.models.enums import TaskType, TaskStatus
    import asyncio

    async def create_task():
        # 创建数据库任务记录
        task = await Task.create(
            project_id=project_id,
            task_type=TaskType.CHAPTER_SUMMARY_AND_CHARACTERS_EXTRACTION.value,
            status=TaskStatus.PENDING.value,
            progress=0.0,
            metadata={
                "project_id": project_id,
                "ai_model": options.get("ai_model", "gpt-5-mini"),
                "temperature": options.get("temperature", 0.3),
                "force_re_extract": options.get("force_re_extract", False),
                "cache_enabled": options.get("cache_enabled", True),
                "chapter_ids": options.get("chapter_ids"),  # 支持指定章节ID列表
                "limit_chapters": options.get("limit_chapters"),
            },
        )
        return task.id

    # 同步运行创建任务
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        db_task_id = loop.run_until_complete(create_task())
    finally:
        loop.close()

    # 启动Celery任务
    celery_result = extract_chapters.delay(db_task_id)
    return celery_result.id


def translation_tasks_chinese_to_english(project_id: str, chapter_ids: List[str], options: Dict[str, Any]) -> str:
    """
    便利函数：启动中翻英翻译任务

    Args:
        project_id: 项目ID
        chapter_ids: 章节ID列表
        options: 翻译选项

    Returns:
        str: Celery任务ID
    """
    # 直接启动Celery任务，在任务内部创建数据库记录
    celery_result = translate_chapter_to_english.delay(project_id, chapter_ids, options)
    return celery_result.id


def translation_tasks_english_to_multilingual(
    project_id: str,
    chapter_ids: List[str],
    target_language: str,
    options: Dict[str, Any],
) -> str:
    """
    便利函数：启动英翻多语种翻译任务

    Args:
        project_id: 项目ID
        chapter_ids: 章节ID列表
        target_language: 目标语言
        options: 翻译选项

    Returns:
        str: Celery任务ID
    """
    # 直接启动Celery任务，在任务内部创建数据库记录
    celery_result = translate_chapter_to_multilingual.delay(project_id, chapter_ids, target_language, options)
    return celery_result.id


# ============== 任务映射字典 ==============

# 定义任务类型到Celery函数的映射关系
TASK_MAPPING = {
    "DOCUMENT_PROCESS": process_novel_document,
    "KNOWLEDGE_EXTRACT_WORLDVIEW": extract_worldview,
    "KNOWLEDGE_EXTRACT_CHARACTERS": extract_chapters,
    "TRANSLATE_EN": translate_chapter_to_english,
    "TRANSLATE_OTHER": translate_chapter_to_multilingual,
    "EXPORT": export_translations_to_word,
}
