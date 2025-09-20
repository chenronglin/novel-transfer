"""
模型枚举定义
根据设计文档定义项目、章节、翻译、任务等状态枚举
"""

from enum import Enum


class ProjectStatus(str, Enum):
    """项目状态枚举 - 根据设计文档定义的工作流程状态机"""

    # 核心工作流状态（按人工操作步骤）
    CREATED = "created"  # 已创建并上传文档
    DOCUMENT_PROCESSED = "document_processed"  # 文档处理完成，等待人工启动知识库提取
    EXTRACTING_KNOWLEDGE = "extracting_knowledge"  # 知识库提取中
    KNOWLEDGE_EXTRACTED = "knowledge_extracted"  # 知识库提取完成，等待人工审核
    KNOWLEDGE_APPROVED = "knowledge_approved"  # 知识库审核通过，可以开始翻译和导出
    # 项目结束状态（人工决定）
    CLOSED = "closed"  # 项目正常结束
    CANCELLED = "cancelled"  # 项目取消


class TranslationStatus(str, Enum):
    """翻译状态枚举"""

    PENDING = "pending"  # 等待翻译
    COMPLETED = "completed"  # 翻译完成
    FAILED = "failed"  # 翻译失败


class TaskStatus(str, Enum):
    """任务状态枚举"""

    PENDING = "pending"  # 等待中
    PROCESSING = "processing"  # 执行中
    COMPLETED = "completed"  # 已完成
    FAILED = "failed"  # 失败


class TaskType(str, Enum):
    """任务类型枚举"""

    DOCUMENT_PROCESSING = "document_processing"  # 文档处理任务
    # 知识库提取任务 - 拆分为三个个独立的任务
    WORLDVIEW_EXTRACTION = "worldview_extraction"  # 世界观提取任务
    TERMINOLOGY_EXTRACTION = "terminology_extraction"  # 术语库提取任务
    # 章节概要与人物提取任务
    CHAPTER_SUMMARY_AND_CHARACTERS_EXTRACTION = "chapter_summary_and_characters_extraction"
    # 翻译任务
    ENGLISH_TRANSLATION = "english_translation"  # 英文翻译任务
    MULTILINGUAL_TRANSLATION = "multilingual_translation"  # 小语种翻译任务
    # 后处理任务
    DOCUMENT_EXPORT = "document_export"  # 文档导出任务


class PromptType(str, Enum):
    """提示词类型枚举"""

    TRANSLATION = "translation"  # 翻译提示词
    KNOWLEDGE_EXTRACTION = "knowledge_extraction"  # 知识库提取提示词
    REVIEW = "review"  # 审核提示词
    OPTIMIZATION = "optimization"  # 优化提示词
    CHAPTER_SUMMARY = "chapter_summary"  # 章节概要提取提示词

    # 翻译流程专用提示词类型
    FIRST_ROUND_TRANSLATION = "first_round_translation"  # 第一轮翻译提示词
    SECOND_ROUND_OPTIMIZATION = "second_round_optimization"  # 第二轮优化提示词
    MULTILINGUAL_TRANSLATION = "multilingual_translation"  # 小语种翻译提示词


class LanguageCode(str, Enum):
    """语言代码枚举"""

    ZH_CN = "zh"  # 中文（简体）
    EN = "en"  # 英文
    DE = "de"  # 德文
    FR = "fr"  # 法文
    IT = "it"  # 意大利文
    ES = "es"  # 西班牙文（西班牙）
    PT = "pt"  # 葡萄牙文（葡萄牙）


class Genre(str, Enum):
    """小说类型枚举"""

    FANTASY = "玄幻"  # 玄幻
    HISTORICAL = "历史"  # 历史
    URBAN = "都市"  # 都市
    SCI_FI = "科幻"  # 科幻
    MARTIAL_ARTS = "武侠"  # 武侠
    ROMANCE = "言情"  # 言情
    MYSTERY = "悬疑"  # 悬疑
    HORROR = "恐怖"  # 恐怖
    COMEDY = "喜剧"  # 喜剧
    OTHER = "其他"  # 其他
