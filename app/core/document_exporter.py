"""
翻译导出器 - Translation Exporter

功能：
1. 根据项目ID和目标语言导出完整的翻译结果为Word文档
2. 支持多语言导出（英文、德语、法语等）
3. 统一处理中翻英和英翻小语种的导出
4. 仅包含项目基本信息和翻译内容，不包含世界观、角色、术语等信息
5. 保持原文格式结构，支持章节分页
"""

import logging
import os
from dataclasses import dataclass
from datetime import datetime
from difflib import SequenceMatcher
from itertools import zip_longest
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from docx import Document
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
from docx.shared import RGBColor

# 导入当前系统的数据库模型
from app.models import (
    Chapter,
    Project,
    Translation,
)


# 导入数据库配置
from app.config import settings
from tortoise import Tortoise


async def _ensure_connection() -> bool:
    """确保 ORM 连接已就绪并返回是否由当前调用初始化"""

    if getattr(Tortoise, "_inited", False):
        try:
            Tortoise.get_connection("default")
            return False
        except KeyError:
            # _inited 标记可能存在但连接已被清理，继续初始化
            pass

    await Tortoise.init(
        db_url=settings.database_url,
        modules={"models": ["app.models"]},
    )
    return True


logger = logging.getLogger(__name__)


@dataclass
class ExportResult:
    """导出结果数据结构"""

    success: bool
    output_path: Optional[str]
    project_id: str
    language: str
    chapter_count: int
    translated_chapters: int
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = None


class DocumentExporter:
    """文档导出器 - 负责将翻译结果导出为Word文档"""

    def __init__(self):
        self.logger = logging.getLogger(__name__)

    async def export_project_translation(
        self,
        project_id: str,
        target_language: str = "en",
        output_dir: str = "exports",
        filename: Optional[str] = None,
    ) -> ExportResult:
        """
        导出项目翻译结果为Word文档

        Args:
            project_id: 项目ID
            target_language: 目标语言代码
            output_dir: 输出目录
            filename: 自定义文件名（可选）

        Returns:
            ExportResult: 导出结果
        """
        initialized_here = await _ensure_connection()
        try:
            return await self._export_project_translation_with_connection(
                project_id=project_id,
                target_language=target_language,
                output_dir=output_dir,
                filename=filename,
            )
        finally:
            if initialized_here:
                await Tortoise.close_connections()

    async def _export_project_translation_with_connection(
        self,
        project_id: str,
        target_language: str,
        output_dir: str,
        filename: Optional[str],
    ) -> ExportResult:
        """执行导出逻辑，假设数据库连接已准备就绪"""
        try:
            self.logger.info(f"Starting export for project {project_id}, language {target_language}")

            # 1. 获取项目数据
            project_data = await self._get_project_data(project_id)
            if not project_data:
                return ExportResult(
                    success=False,
                    output_path=None,
                    project_id=str(project_id),
                    language=target_language,
                    chapter_count=0,
                    translated_chapters=0,
                    error_message=f"Project {project_id} not found",
                )

            # 2. 获取翻译数据
            translations = await self._get_translation_data(project_id, target_language)

            # 3. 创建Word文档
            doc = Document()

            # 4. 添加项目信息
            self._add_project_header(doc, project_data, target_language)

            # 5. 添加翻译内容
            await self._add_translation_content(doc, translations, project_id)

            # 6. 保存文档
            output_path = self._save_document(
                doc,
                project_data["project"],
                target_language,
                output_dir,
                filename,
            )

            # 6a. 创建并保存CLEAN版本的文档
            clean_doc = Document()

            # 获取对应的章节信息并排序
            chapter_ids = [t.chapter_id for t in translations]
            chapters = await Chapter.filter(id__in=chapter_ids).order_by("chapter_number")

            # 创建翻译映射以便快速查找
            translations_map = {t.chapter_id: t for t in translations}

            # 根据章节顺序获取排序后的翻译
            sorted_translations = [translations_map[c.id] for c in chapters if c.id in translations_map]

            for i, translation in enumerate(sorted_translations):
                translated_text_raw = translation.translated_text or ""
                self._add_formatted_content(clean_doc, translated_text_raw)

                # 在章节之间添加分页符
                if i < len(sorted_translations) - 1:
                    clean_doc.add_page_break()

            clean_filename = f"{project_data['project'].id}/{project_data['project'].name}_{target_language}_CLEAN.docx"
            self._save_document(
                doc=clean_doc,
                project=project_data["project"],
                language=target_language,
                output_dir=output_dir,
                filename=clean_filename,
            )

            # 7. 构建结果
            result = ExportResult(
                success=True,
                output_path=output_path,
                project_id=str(project_id),
                language=target_language,
                chapter_count=len(project_data["chapters"]),
                translated_chapters=len(translations),
                metadata={
                    "project_name": project_data["project"].name,
                    "author": project_data["project"].author,
                    "export_timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "file_size": os.path.getsize(output_path) if output_path else 0,
                },
            )

            self.logger.info(f"Export completed successfully: {output_path}")
            return result

        except Exception as e:
            self.logger.error(f"Export failed for project {project_id}: {str(e)}")
            return ExportResult(
                success=False,
                output_path=None,
                project_id=str(project_id),
                language=target_language,
                chapter_count=0,
                translated_chapters=0,
                error_message=str(e),
            )

    async def _get_project_data(self, project_id: str) -> Optional[Dict[str, Any]]:
        """获取项目数据，包括基本信息和章节列表"""
        try:
            # 获取项目基本信息
            project = await Project.get_or_none(id=project_id)
            if not project:
                return None

            # 获取章节列表
            chapters = await Chapter.filter(project_id=project_id).order_by("chapter_number")

            return {
                "project": project,
                "chapters": chapters,
            }

        except Exception as e:
            self.logger.error(f"Failed to get project data: {str(e)}")
            return None

    async def _get_translation_data(self, project_id: str, target_language: str) -> List[Translation]:
        """获取翻译数据"""
        try:
            # 获取项目的所有章节
            chapters = await Chapter.filter(project_id=project_id)
            chapter_ids = [chapter.id for chapter in chapters]

            # 获取这些章节的翻译数据
            translations = await Translation.filter(
                chapter_id__in=chapter_ids,
                target_language=target_language,
                status="completed",
            )
            return translations
        except Exception as e:
            self.logger.error(f"Failed to get translation data: {str(e)}")
            return []

    def _add_project_header(self, doc: Document, project_data: Dict[str, Any], target_language: str) -> None:
        """添加项目头部信息"""
        # 添加项目头部信息
        project = project_data["project"]

        # 标题
        title = doc.add_heading(project.name, 0)
        title.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER

        # 添加项目信息表格
        table = doc.add_table(rows=0, cols=2)
        table.style = "Light Shading Accent 1"

        self._add_table_row(table, "项目名称", project.name)
        if project.author:
            self._add_table_row(table, "作者", project.author)
        self._add_table_row(table, "小说类型", project.genre)
        self._add_table_row(table, "目标语言", target_language)
        self._add_table_row(table, "源语言", project.source_language)
        self._add_table_row(table, "导出时间", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

        doc.add_page_break()

    async def _add_translation_content(self, doc: Document, translations: List[Translation], project_id: str) -> None:
        """添加翻译内容"""
        if not translations:
            doc.add_heading("翻译内容", level=1)
            doc.add_paragraph("暂无翻译内容", style="Intense Quote")
            return

        doc.add_heading("翻译内容", level=1)

        # 获取对应的章节信息
        chapter_ids = [translation.chapter_id for translation in translations]
        chapters = await Chapter.filter(id__in=chapter_ids).order_by("chapter_number")

        # 创建章节ID到章节对象的映射
        chapter_map = {chapter.id: chapter for chapter in chapters}

        for translation in translations:
            chapter = chapter_map.get(translation.chapter_id)
            if not chapter:
                continue

            # 章节标题
            chapter_title = f"第{chapter.chapter_number}章"
            if chapter.title:
                chapter_title += f" {chapter.title}"
            doc.add_heading(chapter_title, level=2)

            # 获取翻译内容 - 使用 translated_text 作为最终翻译结果
            translated_text_raw = translation.translated_text or ""
            translated_text = translated_text_raw.replace("\r\n", "\n").replace("\n\n", "\n")
            if translated_text:
                # 添加翻译内容，保持段落格式
                self._add_formatted_content(doc, translated_text)
            else:
                # 没有翻译内容
                doc.add_paragraph("（此章节暂无翻译）", style="Intense Quote")

            self._add_revision_record(doc, translation)

            # 章节间分页（除了最后一章）
            if translation != translations[-1]:
                doc.add_page_break()

    def _add_formatted_content(self, doc: Document, content: str) -> None:
        """添加格式化的内容，保持原文的段落结构"""
        if not content:
            return

        # 按段落分割内容
        paragraphs = content.split("\n")

        for para_text in paragraphs:
            para_text = para_text.strip()
            if para_text:
                # 非空段落
                doc.add_paragraph(para_text)
            else:
                # 空行，添加空段落保持间距
                doc.add_paragraph()

    def _save_document(
        self,
        doc: Document,
        project: Project,
        language: str,
        output_dir: str,
        filename: Optional[str] = None,
    ) -> str:
        """保存文档并返回文件路径"""
        output_path = Path(output_dir)

        # 构建文件名 - 按照用户要求的格式：project.id/project.name_语言.docx
        if filename:
            if not filename.endswith(".docx"):
                filename += ".docx"
        else:
            filename = f"{project.id}/{project.name}_{language}.docx"

        file_path = output_path / filename

        # 在保存文件之前，确保目标目录存在
        file_path.parent.mkdir(parents=True, exist_ok=True)

        doc.save(str(file_path))

        return str(file_path)

    def _add_table_row(self, table, label: str, value: str) -> None:
        """向表格添加一行数据"""
        row_cells = table.add_row().cells
        row_cells[0].text = label
        row_cells[1].text = value

        # 设置标签为粗体
        for paragraph in row_cells[0].paragraphs:
            for run in paragraph.runs:
                run.bold = True

        return row_cells

    def _add_revision_record(self, doc: Document, translation: Translation) -> None:
        """追加章节修订记录"""
        original = translation.optimized_translation or ""
        optional = translation.translated_text or ""
        diffs = self._calculate_line_diffs(original, optional)

        doc.add_paragraph("【修订记录】：")

        if not diffs:
            doc.add_paragraph("无修订")
            return

        table = doc.add_table(rows=1, cols=2)
        table.style = "Light Shading Accent 1"

        header_cells = table.rows[0].cells
        header_cells[0].text = "AI原文"
        header_cells[1].text = "修订后"

        for cell in header_cells:
            for paragraph in cell.paragraphs:
                for run in paragraph.runs:
                    run.bold = True

        for diff in diffs:
            row_cells = table.add_row().cells
            self._write_segments_to_cell(row_cells[0], diff["original_segments"])
            self._write_segments_to_cell(row_cells[1], diff["optional_segments"])

        doc.add_paragraph()

    @staticmethod
    def _calculate_line_diffs(original: str, optional: str) -> List[Dict[str, List[Tuple[str, str]]]]:
        """逐行比对翻译差异"""
        original_lines = original.replace("\r\n", "\n").split("\n")
        optional_lines = optional.replace("\r\n", "\n").split("\n")

        diffs: List[Dict[str, List[Tuple[str, str]]]] = []

        for original_line, optional_line in zip_longest(original_lines, optional_lines, fillvalue=""):
            if not original_line.strip() and not optional_line.strip():
                continue

            if original_line != optional_line:
                original_segments, optional_segments = DocumentExporter._diff_line_segments(original_line, optional_line)
                diffs.append(
                    {
                        "original_segments": original_segments,
                        "optional_segments": optional_segments,
                    }
                )

        return diffs

    @staticmethod
    def _diff_line_segments(original_line: str, optional_line: str) -> Tuple[List[Tuple[str, str]], List[Tuple[str, str]]]:
        """生成逐段差异数据"""
        matcher = SequenceMatcher(None, original_line, optional_line)
        original_segments: List[Tuple[str, str]] = []
        optional_segments: List[Tuple[str, str]] = []

        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            original_fragment = original_line[i1:i2]
            optional_fragment = optional_line[j1:j2]

            if tag == "equal":
                if original_fragment:
                    original_segments.append(("equal", original_fragment))
                if optional_fragment:
                    optional_segments.append(("equal", optional_fragment))
                continue

            if tag in {"replace", "delete"} and original_fragment:
                original_segments.append(("diff", original_fragment))
            if tag in {"replace", "insert"} and optional_fragment:
                optional_segments.append(("diff", optional_fragment))

        return original_segments, optional_segments

    @staticmethod
    def _write_segments_to_cell(cell, segments: List[Tuple[str, str]]) -> None:
        """写入差异段并高亮不同内容"""
        cell.text = ""
        paragraph = cell.paragraphs[0] if cell.paragraphs else cell.add_paragraph()

        for status, segment_text in segments:
            if not segment_text:
                continue

            run = paragraph.add_run(segment_text)
            if status != "equal":
                run.font.color.rgb = RGBColor(255, 0, 0)

    async def export_multiple_languages(self, project_id: str, target_languages: List[str], output_dir: str = "exports") -> List[ExportResult]:
        """
        批量导出多种语言的翻译结果

        Args:
            project_id: 项目ID
            target_languages: 目标语言列表
            output_dir: 输出目录

        Returns:
            List[ExportResult]: 导出结果列表
        """
        results = []
        initialized_here = await _ensure_connection()

        try:
            for language in target_languages:
                self.logger.info(f"Exporting project {project_id} to language {language}")
                result = await self._export_project_translation_with_connection(
                    project_id=project_id,
                    target_language=language,
                    output_dir=output_dir,
                    filename=None,
                )
                results.append(result)

            return results
        finally:
            if initialized_here:
                await Tortoise.close_connections()

    async def get_export_stats(self, project_id: str) -> Dict[str, Any]:
        """获取项目导出统计信息"""
        initialized_here = await _ensure_connection()
        try:
            project = await Project.get_or_none(id=project_id)
            if not project:
                return {"error": "Project not found"}

            chapters_count = await Chapter.filter(project_id=project_id).count()

            # 统计各语言的翻译完成情况
            language_stats = {}

            # 获取项目的所有章节
            chapters = await Chapter.filter(project_id=project_id)
            chapter_ids = [chapter.id for chapter in chapters]

            # 获取这些章节的翻译语言
            translations = await Translation.filter(chapter_id__in=chapter_ids).distinct().values_list("target_language", flat=True)
            target_languages = list(translations)

            for language in target_languages:
                completed_translations = await Translation.filter(
                    chapter_id__in=chapter_ids,
                    target_language=language,
                    status="completed",
                ).count()

                language_stats[language] = {
                    "total_chapters": chapters_count,
                    "translated_chapters": completed_translations,
                    "completion_rate": (completed_translations / chapters_count * 100 if chapters_count > 0 else 0),
                }

            return {
                "project_id": project_id,
                "project_name": project.name,
                "total_chapters": chapters_count,
                "language_stats": language_stats,
            }

        except Exception as e:
            self.logger.error(f"Failed to get export stats: {str(e)}")
            return {"error": str(e)}
        finally:
            if initialized_here:
                await Tortoise.close_connections()


# 便捷函数
async def export_project_translation(
    project_id: str,
    target_language: str = "en-US",
    output_dir: str = "exports",
    filename: Optional[str] = None,
) -> ExportResult:
    """
    便捷函数：导出项目翻译

    Args:
        project_id: 项目ID
        target_language: 目标语言
        output_dir: 输出目录
        filename: 文件名

    Returns:
        ExportResult: 导出结果
    """
    exporter = DocumentExporter()
    return await exporter.export_project_translation(
        project_id=project_id,
        target_language=target_language,
        output_dir=output_dir,
        filename=filename,
    )


async def export_all_project_languages(project_id: str, output_dir: str = "exports") -> List[ExportResult]:
    """
    便捷函数：导出项目所有目标语言的翻译

    Args:
        project_id: 项目ID
        output_dir: 输出目录

    Returns:
        List[ExportResult]: 导出结果列表
    """
    initialized_here = await _ensure_connection()

    try:
        # 获取项目的所有章节
        chapters = await Chapter.filter(project_id=project_id)
        chapter_ids = [chapter.id for chapter in chapters]

        # 获取这些章节的翻译语言
        translations = await Translation.filter(chapter_id__in=chapter_ids).distinct().values_list("target_language", flat=True)
        target_languages = list(translations)

        if not target_languages:
            return []

        exporter = DocumentExporter()
        return await exporter.export_multiple_languages(
            project_id=project_id,
            target_languages=target_languages,
            output_dir=output_dir,
        )
    finally:
        if initialized_here:
            await Tortoise.close_connections()
