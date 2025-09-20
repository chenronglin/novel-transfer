# 核心功能模块和任务模块文档

## 概述

本文档描述了AI小说翻译系统的核心功能模块（`app/core/`）和异步任务模块（`app/tasks/`），为前端开发API接口提供技术参考。

## 系统架构

```
前端API → FastAPI路由 → Celery异步任务 → 核心业务模块 → 数据库存储
```

### 处理流程

1. **中文小说翻译流程（7步）**：
   - 文档处理 → 世界观提取 → 章节分析 → 角色术语整理 → 人工审核 → AI翻译 → 导出

2. **英文小说翻译流程（3步）**：
   - 文档处理 → AI翻译 → 导出

---

## 核心功能模块 (`app/core/`)

### 1. 文档处理模块 (`document_processor.py`)

**功能**：文档解析和章节切分

**核心函数**：
```python
async def process_document(project_id: str) -> Dict[str, Any]
```

**功能步骤**：
1. 验证项目和文件路径
2. 读取文档内容（支持 .txt, .docx, .doc）
3. 清理和验证内容
4. 自动章节切分
5. 保存到数据库并计算统计信息

**返回结果**：
```json
{
    "project_id": "项目ID",
    "chapters_detected": 15,
    "total_words": 45000,
    "average_chapter_length": 3000,
    "processing_steps_completed": ["project_validation", "content_reading", ...]
}
```

**支持格式**：
- `.txt`: UTF-8编码的纯文本
- `.docx`: Microsoft Word 文档
- `.doc`: 旧版Word文档（作为文本处理）

**章节识别模式**：
- 中文：`第一章`、`第二章`等
- 英文：`Chapter 1`、`Chapter I`等
- 番外：`番外`

---

### 2. 世界观提取模块 (`worldview_extraction.py`)

**功能**：从小说中提取世界观设定信息

**核心函数**：
```python
async def worldview_extraction_core(
    project_id: str,
    ai_model: str = "gpt-5-mini",
    temperature: float = 0.3,
    force_re_extract: bool = False,
    cache_enabled: bool = True,
    progress_callback = None
) -> Dict[str, Any]
```

**提取内容**：
- **背景设定**：故事发生的时代、地点背景
- **魔法系统**：魔法规则、能力体系（如适用）
- **世界规则**：世界运行的基本法则
- **文化背景**：社会制度、习俗传统
- **科技水平**：技术发展程度

**返回结果**：
```json
{
    "project_id": "项目ID",
    "extraction_method": "ai_analysis",
    "worldview_data": {
        "background": "故事背景描述",
        "magic_system": "魔法系统说明",
        "world_rules": "世界规则",
        "culture": "文化背景",
        "technology_level": "科技水平"
    },
    "status": "completed",
    "cache_used": false
}
```

---

### 3. 章节分析模块 (`chapter_extraction.py`)

**功能**：提取章节摘要、角色信息和术语

**核心函数**：
```python
async def chapter_extraction_core(
    project_id: str,
    limit_chapters: Optional[int] = None,
    chapter_ids: Optional[List[int]] = None,
    ai_model: str = "gpt-5-mini",
    temperature: float = 0.3,
    force_re_extract: bool = False,
    cache_enabled: bool = True,
    progress_callback = None
) -> Dict[str, Any]
```

**提取内容**：
- **章节摘要**：每章的主要情节概述
- **角色信息**：出场角色的中英文名称、角色定位、别名
- **术语信息**：专业术语的中英文对照

**角色信息结构**：
```json
{
    "角色中文名": {
        "english_name": "英文名",
        "role": "主角/配角/反派",
        "aliases": [
            {"zh": "中文别名", "en": "英文别名"}
        ]
    }
}
```

**返回结果**：
```json
{
    "project_id": "项目ID",
    "processed_chapters": 10,
    "extracted_characters": 25,
    "extracted_terminologies": 15,
    "status": "completed",
    "chapters_updated": [1, 2, 3, ...],
    "characters_saved": ["主角名", "配角名", ...],
    "terminologies_saved": ["术语1", "术语2", ...]
}
```

---

### 4. 中译英翻译模块 (`chinese_to_english_translator.py`)

**功能**：将中文章节翻译为英文

**核心类**：
```python
class ChineseToEnglishTranslator:
    async def translate_chapter(
        self,
        project_id: str,
        chapter_number: int,
        ai_model: str = "gpt-5-mini",
        temperature: float = 0.7,
        enable_optimization: bool = True
    ) -> Dict[str, Any]
```

**翻译流程**：
1. **获取上下文**：使用章节的 `get_context_prompt()` 方法
2. **文本标注**：替换角色名和术语为英文
3. **第一轮翻译**：基础翻译
4. **质量检查**：检查翻译长度（必须≥原文10%）
5. **立即保存**：第一轮翻译完成后立即保存
6. **第二轮优化**：优化翻译质量（可选）

**质量控制**：
- 翻译结果为空 → 标记为失败
- 翻译长度 < 原文10% → 标记为失败
- 失败的翻译不进行第二轮优化

**返回结果**：
```json
{
    "chapter_number": 1,
    "original_text": "原文内容",
    "annotated_text": "标注后文本",
    "first_translation": "第一轮翻译",
    "optimized_translation": "优化翻译（可选）",
    "final_translation": "最终翻译",
    "translation_failed": false,
    "translation_record_id": 123
}
```

---

### 5. 英译多语种模块 (`english_to_multilingual_translator.py`)

**功能**：将英文翻译为小语种（德语、法语、西班牙语等）

**核心类**：
```python
class EnglishToMultilingualTranslator:
    async def translate_chapter(
        self,
        project_id: str,
        chapter_number: int,
        target_language: str,
        ai_model: str = "gpt-5-mini",
        temperature: float = 0.7,
        enable_optimization: bool = True
    ) -> Dict[str, Any]
```

**支持语言**：
- `de`: 德语 (German)
- `fr`: 法语 (French)
- `es`: 西班牙语 (Spanish)
- `it`: 意大利语 (Italian)
- `pt`: 葡萄牙语 (Portuguese)

**翻译特点**：
- 直接使用英文原文作为源文本
- 支持两轮翻译（基础翻译 + 优化）
- 同样的质量检查机制

---

### 6. 文档导出模块 (`document_exporter.py`)

**功能**：将翻译结果导出为Word文档

**核心类**：
```python
class DocumentExporter:
    async def export_project_translation(
        self,
        project_id: str,
        target_language: str = "en",
        output_dir: str = "exports",
        filename: Optional[str] = None
    ) -> ExportResult
```

**导出内容**：
- 项目基本信息（名称、作者、类型、语言等）
- 翻译内容（按章节组织）
- 自动分页和格式化

**文件命名**：`{project_id}_{language}.docx`

**返回结果**：
```python
@dataclass
class ExportResult:
    success: bool
    output_path: Optional[str]
    project_id: str
    language: str
    chapter_count: int
    translated_chapters: int
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = None
```

---

### 7. 文本标注模块 (`mark_annotator.py`)

**功能**：将文本中的角色名和术语替换为英文

**核心函数**：
```python
async def annotate_chapter_text(text: str, project_id: str) -> str
def clean_format(text: str) -> str
```

**处理逻辑**：
1. 从数据库加载角色和术语映射
2. 按长度优先级进行替换（避免短词覆盖长词）
3. 返回标注后的文本

---

## 异步任务模块 (`app/tasks/`)

### 1. 基础任务类 (`base_task.py`)

**功能**：提供任务生命周期管理和状态跟踪

**核心类**：
```python
class BaseTask(Task):
    def on_start(self, task_id, args, kwargs)    # 任务开始
    def on_success(self, retval, task_id, ...)   # 任务成功
    def on_failure(self, exc, task_id, ...)      # 任务失败
    def update_progress(self, progress, message) # 更新进度

class NovelProcessingTask(BaseTask):
    # 小说处理专用基类
```

**状态管理**：
- `pending`: 等待执行
- `processing`: 正在执行
- `completed`: 执行成功
- `failed`: 执行失败
- `retrying`: 重试中

---

### 2. 任务编排 (`novel_tasks.py`)

#### 文档处理任务
```python
@celery_app.task(name="app.tasks.novel_tasks.process_novel_document")
async def process_novel_document(self, db_task_id: int) -> Dict[str, Any]
```
- 队列：`document_processing`
- 调用：`document_processor.process_document()`
- 参数传递：通过 Task.metadata 字段
  - `project_id`: 项目ID（必需）

#### 知识库提取任务
```python
# 单独提取世界观
@celery_app.task(name="app.tasks.novel_tasks.extract_worldview")
async def extract_worldview(self, db_task_id: int) -> Dict[str, Any]

# 提取章节摘要、角色和术语（整合任务）
@celery_app.task(name="app.tasks.novel_tasks.extract_chapters")
async def extract_chapters(self, db_task_id: int) -> Dict[str, Any]
```
- 队列：`knowledge_extraction`
- 调用对应的 core 模块函数
- 参数传递：通过 Task.metadata 字段
  - `project_id`: 项目ID（必需）
  - `ai_model`: AI模型，默认 "gpt-5-mini"
  - `temperature`: 温度参数，默认 0.3
  - `force_re_extract`: 强制重新提取，默认 false
  - `cache_enabled`: 启用缓存，默认 true
  - `limit_chapters`: 限制章节数（可选）
  - `chapter_ids`: 指定章节ID列表（可选）

#### 翻译任务
```python
# 中译英
@celery_app.task(name="app.tasks.novel_tasks.translate_chapter_to_english")
async def translate_chapter_to_english(
    self, project_id: str, chapter_ids: List[str], options: Dict[str, Any]
) -> Dict[str, Any]

# 英译多语种
@celery_app.task(name="app.tasks.novel_tasks.translate_chapter_to_multilingual")
async def translate_chapter_to_multilingual(
    self, project_id: str, chapter_ids: List[str],
    target_language: str, options: Dict[str, Any]
) -> Dict[str, Any]
```
- 队列：`translation`
- 支持批量章节翻译
- 实时进度更新
- 参数传递：直接通过函数参数 + 内部创建 Task 记录
  - `project_id`: 项目ID（必需）
  - `chapter_ids`: 章节ID列表（必需）
  - `target_language`: 目标语言（多语种翻译必需）
  - `options` 包含：
    - `ai_model`: AI模型，默认 "gpt-5-mini"
    - `temperature`: 温度参数，默认 0.7
    - `enable_optimization`: 启用二轮优化，默认 true

#### 导出任务
```python
@celery_app.task(name="app.tasks.novel_tasks.export_translations_to_word")
async def export_translations_to_word(self, db_task_id: int) -> Dict[str, Any]
```
- 队列：`postprocessing`
- 支持多语言批量导出
- 参数传递：通过 Task.metadata 字段
  - `project_id`: 项目ID（必需）
  - `target_languages`: 目标语言列表，默认 ["en"]
  - `output_dir`: 输出目录，默认 "storage/exports"

---

### 3. Celery配置 (`celery_app.py`)

**队列配置**：
- `default`: 默认队列
- `document_processing`: 文档处理
- `knowledge_extraction`: 知识库提取
- `translation`: 翻译任务
- `postprocessing`: 后处理（导出等）

**任务路由**：
```python
task_routes = {
    "app.tasks.novel_tasks.process_novel_document": {"queue": "document_processing"},
    "app.tasks.novel_tasks.extract_worldview": {"queue": "knowledge_extraction"},
    "app.tasks.novel_tasks.extract_chapters": {"queue": "knowledge_extraction"},
    "app.tasks.novel_tasks.translate_chapter_to_english": {"queue": "translation"},
    "app.tasks.novel_tasks.translate_chapter_to_multilingual": {"queue": "translation"},
    "app.tasks.novel_tasks.export_translations_to_word": {"queue": "postprocessing"},
}
```

**任务配置**：
- 序列化：JSON
- 超时：软超时30分钟，硬超时60分钟
- 确认：延迟确认（任务完成后确认）
- 时区：Asia/Shanghai

---

## API接口设计建议

### 参数传递机制

系统通过两种方式进行参数传递：

1. **通过 Task.metadata 字段传递参数**（推荐）：
   - 适用于：文档处理、知识库提取、导出任务
   - 前端传递 metadata 数据给后端
   - 后端创建 Task 记录，将前端传递的参数存储在 metadata 字段中
   - 然后启动 Celery 任务，传入 db_task_id

2. **直接通过函数参数传递**：
   - 适用于：翻译任务
   - 前端直接传递参数给任务函数
   - 任务函数内部会创建 Task 记录进行状态跟踪

### 1. 任务启动接口

#### 方案一：通过 metadata 传递参数（推荐）
```http
POST /api/tasks/start
Content-Type: application/json

{
    "task_type": "DOCUMENT_PROCESS|WORLDVIEW_EXTRACT|CHAPTERS_EXTRACT|EXPORT",
    "project_id": "项目ID",
    "metadata": {
        "project_id": "项目ID",
        "ai_model": "gpt-5-mini",
        "temperature": 0.3,
        "force_re_extract": false,
        "cache_enabled": true,
        "limit_chapters": 10,
        "chapter_ids": [1, 2, 3],
        "target_languages": ["en", "de", "fr"],
        "output_dir": "storage/exports"
    }
}
```

#### 方案二：翻译任务直接调用
```http
POST /api/tasks/translate
Content-Type: application/json

{
    "task_type": "TRANSLATE_EN|TRANSLATE_MULTILINGUAL",
    "project_id": "项目ID",
    "chapter_ids": [1, 2, 3],
    "target_language": "de",  // 仅多语种翻译需要
    "options": {
        "ai_model": "gpt-5-mini",
        "temperature": 0.7,
        "enable_optimization": true
    }
}
```

**响应**：
```json
{
    "success": true,
    "task_id": "celery-task-id",
    "db_task_id": 123,
    "message": "任务已启动",
    "metadata": {
        "参数存储在Task表metadata字段中"
    }
}
```

### 2. 后端处理流程示例

```python
# 后端接收前端请求，创建 Task 记录
async def start_task(request_data):
    # 从请求中获取 metadata
    metadata = request_data.get("metadata", {})

    # 创建 Task 数据库记录
    task = await Task.create(
        project_id=request_data["project_id"],
        task_type=TaskType.KNOWLEDGE_EXTRACTION.value,
        status=TaskStatus.PENDING.value,
        progress=0.0,
        metadata=metadata  # 前端传递的参数存储在这里
    )

    # 启动 Celery 任务，传入任务ID
    celery_result = extract_chapters.delay(task.id)

    return {
        "success": True,
        "task_id": celery_result.id,
        "db_task_id": task.id
    }
```

### 3. 任务状态查询

```http
GET /api/tasks/{db_task_id}/status
```

**响应**：
```json
{
    "task_id": 123,
    "status": "processing",
    "progress": 45.5,
    "current_step": "正在翻译第3章...",
    "created_at": "2025-01-15T10:00:00Z",
    "updated_at": "2025-01-15T10:05:00Z",
    "metadata": {
        "project_id": "项目ID",
        "ai_model": "gpt-5-mini",
        "progress_message": "正在翻译第3章...",
        "result": null
    },
    "error_message": null
}
```

### 4. 任务结果获取

```http
GET /api/tasks/{db_task_id}/result
```

**响应**：
```json
{
    "task_id": 123,
    "status": "completed",
    "progress": 100,
    "metadata": {
        "project_id": "项目ID",
        "result": {
            "success": true,
            "message": "翻译完成",
            "processed_chapters": 10,
            "translation_summary": {...}
        }
    }
}
```

### 5. 导出文件下载

```http
GET /api/exports/{project_id}/{language}/download
```

**响应**：
- Content-Type: `application/vnd.openxmlformats-officedocument.wordprocessingml.document`
- Content-Disposition: `attachment; filename="{project_id}_{language}.docx"`

---

## 错误处理

### 常见错误类型

1. **项目不存在**: `项目 {project_id} 不存在`
2. **文件格式错误**: `不支持的文件格式`
3. **章节内容为空**: `章节 {chapter_id} 内容为空，无法翻译`
4. **翻译质量失败**: `翻译结果质量不符合要求`
5. **AI服务错误**: `AI服务调用失败`
6. **数据库错误**: `数据库操作失败`

### 错误响应格式
```json
{
    "success": false,
    "error_code": "TRANSLATION_QUALITY_FAILED",
    "error_message": "第1章翻译失败，翻译结果质量不符合要求",
    "details": {
        "chapter_number": 1,
        "original_length": 3000,
        "translation_length": 150
    }
}
```

---

## 性能和限制

### 并发限制
- 文档处理：1个/项目
- 知识库提取：1个/项目
- 翻译任务：2-3个/项目
- 导出任务：无限制

### 资源使用
- 内存：每个翻译任务约200-500MB
- 存储：缓存文件约50-100MB/项目
- AI API：每章约1-3次调用

### 处理时间估算
- 文档处理：1-5分钟/项目
- 世界观提取：5-15分钟/项目
- 章节分析：30秒-2分钟/章
- 翻译任务：1-3分钟/章
- 文档导出：30秒-2分钟/语言

---

## 测试验证

项目包含完整的测试用例：

- `test_document_processor.py`: 文档处理测试
- `test_worldview_extraction.py`: 世界观提取测试
- `test_chapter_extraction.py`: 章节分析测试
- `test_chinese_to_english_translator.py`: 中译英测试
- `test_english_to_multilingual_translator.py`: 英译多语种测试
- `test_document_exporter.py`: 文档导出测试
- `test_tasks_module.py`: 任务模块测试

运行测试：
```bash
uv run test/test_{module_name}.py
```

---

## 部署要求

### 环境依赖
- Python 3.11+
- Redis (Celery broker)
- MySQL 8.0+ (数据库)
- OpenRouter API Key (AI服务)

### 启动服务
```bash
# 启动 Celery Worker
celery -A app.tasks.celery_app worker --loglevel=info

# 启动 FastAPI 服务
uvicorn app.main:app --host 0.0.0.0 --port 8000

# 启动 Celery 监控（可选）
celery -A app.tasks.celery_app flower
```

### 配置文件
主要配置在 `app/config.py` 和 `.env` 文件中：
- `DATABASE_URL`: MySQL连接字符串
- `CELERY_BROKER_URL`: Redis连接字符串
- `OPENAI_API_KEY`: AI服务密钥
- `CACHE_PATH`: 缓存文件路径

---

本文档提供了完整的技术参考，前端开发团队可以基于这些接口和数据结构设计相应的用户界面。