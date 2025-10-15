"""
文档处理核心模块
与任务无关的文档处理业务逻辑
"""

import re
from typing import Dict, List, Any, Optional, Tuple
from pathlib import Path

from app.models.enums import ProjectStatus


class DocumentProcessor:
    """
    文档处理核心类
    提供与任务无关的文档处理业务逻辑
    """

    def __init__(self):
        self.allowed_extensions = {".txt", ".doc", ".docx"}
        self.min_content_length = 10

    # ===== 6个核心业务处理步骤 =====

    async def validate_project_and_get_file_path(self, project_id: str) -> Tuple[Path, Any]:
        """
        步骤1: 验证项目是否存在并获取文件路径

        Args:
            project_id: 项目ID

        Returns:
            Tuple[Path, Any]: 文档路径和项目实例

        Raises:
            ValueError: 项目不存在或文件路径无效
        """
        from app.models import Project

        # 获取项目信息
        try:
            project = await Project.get(id=project_id)
        except Exception:
            raise ValueError(f"项目 {project_id} 不存在")

        # 构建文档文件的完整路径
        document_path = project.document_file_absolute_path
        if not document_path:
            raise ValueError("项目未上传文档文件")

        if not document_path.exists():
            raise ValueError(f"文档文件不存在: {document_path}")

        return document_path, project

    async def read_document_content(self, project_id: str, document_path: Optional[Path] = None) -> str:
        """
        步骤2: 读取文档内容

        Args:
            project_id: 项目ID
            document_path: 文档路径（可选，如果为None则内部获取）

        Returns:
            str: 文档内容

        Raises:
            ValueError: 文档读取失败
        """
        from app.models import Project

        # 如果未提供文档路径，则获取
        if document_path is None:
            project = await Project.get(id=project_id)
            document_path = project.document_file_absolute_path
            if not document_path:
                raise ValueError("项目未上传文档文件")

        file_extension = document_path.suffix.lower()

        try:
            # 根据文件类型选择合适的文档读取方法
            if file_extension in [".txt"]:
                # 直接读取纯文本文件
                with open(document_path, "r", encoding="utf-8") as f:
                    content = f.read()
                print(f"文本文件读取成功: {len(content)} 字符")
                return content

            elif file_extension == ".docx":
                # 使用python-docx读取Word文档
                try:
                    import docx

                    doc = docx.Document(str(document_path))
                    paragraphs = []
                    for paragraph in doc.paragraphs:
                        if paragraph.text.strip():
                            paragraphs.append(paragraph.text)
                    content = "\n".join(paragraphs)
                    print(f"DOCX文档读取成功: {len(content)} 字符")
                    return content
                except ImportError:
                    raise ValueError("读取DOCX文件需要安装python-docx库")

            else:
                # 对于.doc文件，尝试作为文本文件读取
                try:
                    with open(document_path, "r", encoding="utf-8") as f:
                        content = f.read()
                    print(f"文件读取成功（作为文本处理）: {len(content)} 字符")
                    return content
                except UnicodeDecodeError:
                    # 如果UTF-8解码失败，尝试其他编码
                    for encoding in ["gbk", "gb2312", "latin1"]:
                        try:
                            with open(document_path, "r", encoding=encoding) as f:
                                content = f.read()
                            print(f"文件读取成功（{encoding}编码）: {len(content)} 字符")
                            return content
                        except UnicodeDecodeError:
                            continue
                    raise ValueError("无法读取文件：不支持的编码格式")

            if not content or not content.strip():
                raise ValueError("文档内容为空")

        except Exception as e:
            raise ValueError(f"文档读取失败: {str(e)}")

    async def clean_and_validate_content(self, raw_content: str) -> str:
        """
        步骤4: 清理和验证内容

        Args:
            raw_content: 原始内容

        Returns:
            str: 清理后的内容

        Raises:
            ValueError: 内容验证失败
        """
        if not raw_content or not raw_content.strip():
            raise ValueError("文档内容为空")

        # 基本格式清理
        cleaned_content = self.clean_format(raw_content)

        # 验证内容合理性
        if len(cleaned_content) < self.min_content_length:
            raise ValueError("文档内容太短，可能不是有效的小说文档")

        # 检查是否包含过多的特殊字符
        print(f"文档内容清理完成: {len(raw_content)} -> {len(cleaned_content)} 字符")
        return cleaned_content

    async def split_chapters_from_content(self, project_id: str, content: str) -> Dict[str, Any]:
        """
        步骤5: 从清理后的内容切分章节

        Args:
            project_id: 项目ID
            content: 清理后的文档内容

        Returns:
            Dict[str, Any]: 章节信息

        Raises:
            ValueError: 章节切分失败
        """
        from app.models import Chapter, Project

        # 获取项目实例
        project = await Project.get(id=project_id)

        # 删除数据库中已存在的章节，避免重复
        await Chapter.filter(project_id=project_id).delete()

        # 寻找章节标记
        chapter_markers = self.find_chapter_markers(content)

        if not chapter_markers:
            # 如果没有找到章节标记，将整个文档作为一个章节
            print("未找到章节标记，将整个文档作为单一章节处理")

            await Chapter.create(
                project=project,
                chapter_number=1,
                title="全文",
                original_text=content.strip(),
                word_count=len(content.strip()),
            )

            return {
                "count": 1,
                "total_words": len(content.strip()),
                "chapters": [{"number": 1, "title": "全文", "word_count": len(content.strip())}],
            }

        # 使用章节标记切分文本
        chapters_info = []
        total_words = 0

        # 按行分割文本，便于定位章节
        lines = content.split("\n")
        chapter_starts = []

        # 找到每个章节标记在文本中的位置
        normalized_markers = []
        seen_normalized = set()
        for marker in chapter_markers:
            marker_stripped = marker.strip()
            if not marker_stripped:
                continue
            normalized_marker = self.normalize_chapter_title(marker_stripped)
            if normalized_marker in seen_normalized:
                continue
            seen_normalized.add(normalized_marker)
            normalized_markers.append((marker_stripped, normalized_marker))

        for i, line in enumerate(lines):
            line_stripped = line.strip()
            if not line_stripped:
                continue

            normalized_line = self.normalize_chapter_title(line_stripped)

            for original_marker, normalized_marker in normalized_markers:
                if normalized_line == normalized_marker:
                    title = line_stripped or original_marker
                    chapter_starts.append((i, title))
                    break

        # 如果没有找到章节起始位置，使用模式匹配
        if not chapter_starts:
            patterns = [
                r"^第[一二三四五六七八九十百千万壹贰叁肆伍陆柒捌玖拾佰仟0-9]+章",
                r"^(?:Chapter|CHAPTER)\s+[0-9IVXLC]+",
                r"^番外",
            ]

            for i, line in enumerate(lines):
                line_stripped = line.strip()
                for pattern in patterns:
                    if re.match(pattern, line_stripped):
                        chapter_starts.append((i, line_stripped))
                        break

        # 按识别到的章节标记切分
        if chapter_starts:
            for i, (line_num, title) in enumerate(chapter_starts):
                chapter_number = i + 1

                # 确定章节内容的起始和结束位置
                start_line = line_num
                if i + 1 < len(chapter_starts):
                    end_line = chapter_starts[i + 1][0]
                else:
                    end_line = len(lines)

                # 提取章节内容
                chapter_lines = lines[start_line:end_line]
                chapter_text = "\n".join(chapter_lines).strip()

                if chapter_text:
                    await Chapter.create(
                        project=project,
                        chapter_number=chapter_number,
                        title=title,
                        original_text=chapter_text,
                        word_count=len(chapter_text),
                    )

                    chapters_info.append(
                        {
                            "number": chapter_number,
                            "title": title,
                            "word_count": len(chapter_text),
                        }
                    )
                    total_words += len(chapter_text)
        else:
            # 如果仍然没有找到章节标记，报错不继续处理
            raise ValueError("无法识别章节结构，请确保文档包含明确的章节标记（如：第一章、第二章等）")

        print(f"章节切分完成: 共切分出 {len(chapters_info)} 个章节，总字数 {total_words}")

        return {
            "count": len(chapters_info),
            "total_words": total_words,
            "chapters": chapters_info,
        }

    async def calculate_and_update_project_stats(self, project_id: str, chapters_info: Dict[str, Any]) -> Dict[str, Any]:
        """
        步骤7: 计算统计信息并更新项目

        Args:
            project_id: 项目ID
            chapters_info: 章节信息

        Returns:
            Dict[str, Any]: 统计信息
        """
        from app.models import Project, Chapter

        # 获取项目
        project = await Project.get(id=project_id)

        # 获取所有章节统计信息
        chapters = await Chapter.filter(project_id=project_id).all()

        if not chapters:
            raise ValueError("没有找到任何章节数据")

        # 计算详细统计信息
        chapter_count = len(chapters)
        total_words = sum(ch.word_count or 0 for ch in chapters)
        average_chapter_length = total_words // chapter_count if chapter_count > 0 else 0

        # 计算最长和最短章节
        word_counts = [ch.word_count or 0 for ch in chapters]
        max_chapter_words = max(word_counts) if word_counts else 0
        min_chapter_words = min(word_counts) if word_counts else 0

        # 统计有标题的章节数
        chapters_with_titles = sum(1 for ch in chapters if ch.title and ch.title != "全文")

        # 更新项目统计信息
        project.chapter_count = chapter_count
        project.word_count = total_words
        project.status = ProjectStatus.DOCUMENT_PROCESSED.value
        await project.save()

        stats = {
            "chapter_count": chapter_count,
            "total_words": total_words,
            "average_chapter_length": average_chapter_length,
            "max_chapter_words": max_chapter_words,
            "min_chapter_words": min_chapter_words,
            "chapters_with_titles": chapters_with_titles,
            "document_structure": {
                "has_clear_chapters": len(chapters_info.get("chapters", [])) > 1,
                "chapter_detection_method": ("automatic" if chapters_with_titles > 0 else "fixed_length"),
            },
        }

        print(f"项目统计信息更新完成: {chapter_count}章, {total_words}字, 平均{average_chapter_length}字/章")

        return stats

    # ===== 辅助方法 =====

    def find_chapter_markers(self, full_text: str) -> List[str]:
        """
        自动检测文本中的常见章节模式

        Args:
            full_text: 完整文档内容

        Returns:
            List[str]: 找到的章节标记
        """
        # 先清理文本格式，特别是行首空格
        cleaned_text = self.clean_format(full_text)

        patterns = [
            r"^第[一二三四五六七八九十百千万壹贰叁肆伍陆柒捌玖拾佰仟0-9]+章[ \t]*[^\n]*",
            r"^[一二三四五六七八九十百千万壹贰叁肆伍陆柒捌玖拾佰仟0-9]+章[ \t]*[^\n]*",
            r"^(?:Chapter|CHAPTER)\s+[0-9IVXLC]+[ \t]*[^\n]*",
            r"^(?:Chapter|CHAPTER)\s+[A-Za-z]+[ \t]*[^\n]*",
            r"^番外[^\n]*",
            r"^尾声[^\n]*",
        ]
        found = []
        for pat in patterns:
            matches = re.findall(pat, cleaned_text, re.MULTILINE)
            if matches:
                found.extend(matches)

        # 去除重复项并保持顺序
        seen = set()
        found = [x for x in found if not (x in seen or seen.add(x))]
        return found

    def normalize_chapter_title(self, title: str) -> str:
        """
        标准化章节标题，避免因格式差异导致匹配失败

        Args:
            title: 原始章节标题

        Returns:
            str: 标准化后的章节标题
        """
        if not title:
            return ""

        return re.sub(r"[ \t]+", " ", title.strip())

    def clean_format(self, text: str) -> str:
        """
        清理文档格式并修复常见问题

        Args:
            text: 原始文本内容

        Returns:
            str: 清理后的文本
        """
        # 先按行分割，清理每行的前导和尾随空格
        lines = text.split("\n")
        cleaned_lines = []

        for line in lines:
            # 清理行首和行尾的空格
            cleaned_line = line.strip()
            cleaned_lines.append(cleaned_line)

        # 重新组合文本
        text = "\n".join(cleaned_lines)

        # 将连续的空白字符（空格、制表符、换行符）替换为适当的格式
        text = re.sub(r"[ \t]+", " ", text)  # 多个空格/制表符 -> 单个空格
        text = re.sub(r"\n\s*\n+", "\n\n", text)  # 多个空行 -> 单个空行
        return text.strip()


# 便捷函数，用于直接调用处理流程
async def process_document(project_id: str) -> Dict[str, Any]:
    """
    完整的文档处理流程

    Args:
        project_id: 项目ID

    Returns:
        Dict[str, Any]: 处理结果
    """
    processor = DocumentProcessor()

    # 步骤1: 验证项目并获取文件路径
    document_path, project = await processor.validate_project_and_get_file_path(project_id)

    # 步骤2: 读取文档内容
    raw_content = await processor.read_document_content(project_id, document_path)

    # 步骤3: 清理和验证内容
    cleaned_content = await processor.clean_and_validate_content(raw_content)

    # 步骤4: 切分章节
    chapters_info = await processor.split_chapters_from_content(project_id, cleaned_content)

    # 步骤5: 计算统计信息并更新项目（在切分章节中已完成）

    # 步骤6: 计算最终统计信息
    final_stats = await processor.calculate_and_update_project_stats(project_id, chapters_info)

    return {
        "project_id": project_id,
        "chapters_detected": final_stats.get("chapter_count", 0),
        "total_words": final_stats.get("total_words", 0),
        "average_chapter_length": final_stats.get("average_chapter_length", 0),
        "processing_steps_completed": [
            "project_validation",
            "content_reading",
            "content_cleaning",
            "chapter_splitting",
            "database_storage",
            "stats_calculation",
        ],
    }
