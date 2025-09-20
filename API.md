# AI 小说翻译系统 API 文档

本文件面向前端与集成开发人员，结合 `app/api/` 内实现与实时 OpenAPI (`/openapi.json`) 输出，总结所有公开 REST 接口及异步任务触发方式。

## 基础信息
- **Base URL**：`http://127.0.0.1:8000`
- **API 根路径**：所有业务接口均挂载在 `/api` 下。
- **Content-Type**：`application/json; charset=utf-8`
- **认证**：当前无鉴权拦截，后续如需接入请统一在网关层处理。
- **时间格式**：返回值中的时间字段为 ISO 8601（示例：`2025-01-18T09:30:00+08:00`）。

## 响应约定
所有接口返回统一结构：

```json
// 成功
{
  "result": true,
  "data": {},
  "message": "操作成功"
}

// 失败
{
  "result": false,
  "error_code": "PROJECT_NOT_FOUND",
  "error_message": "项目不存在",
  "details": {
    "progress_message": "可选扩展字段"
  }
}
```

常用错误码一览：
- `PROJECT_NOT_FOUND`：项目不存在或已删除。
- `CHAPTER_NOT_FOUND`、`CHARACTER_NOT_FOUND`、`TERMINOLOGY_NOT_FOUND`、`RULE_NOT_FOUND`、`TRANSLATION_NOT_FOUND`：对应实体缺失。
- `TASK_NOT_FOUND`：任务记录不存在。
- `TASK_ALREADY_RUNNING`：相同类型任务仍在运行。
- `INVALID_PROJECT_STATUS`：当前项目状态不满足接口要求。
- `INVALID_CHAPTER_IDS` / `UNSUPPORTED_LANGUAGE` / `FILE_NOT_FOUND`：参数校验失败。
- `VALIDATION_ERROR`：FastAPI 自动产生的 422 校验错误。

## 公共枚举与约束
- **ProjectStatus**：`created` → `document_processed` → `extracting_knowledge` → `knowledge_extracted` → `knowledge_approved` → (`closed` / `cancelled`)。
- **TaskStatus**：`pending` / `processing` / `completed` / `failed`。
- **TaskType**：`document_processing`、`worldview_extraction`、`chapter_summary_and_characters_extraction`、`english_translation`、`multilingual_translation`、`document_export`。
- **TranslationStatus**：`pending` / `completed` / `failed`。
- **支持语言**：`zh`（中文原稿）、`en`、`de`、`fr`、`it`、`es`、`pt`。

> ⚠️ 异步任务接口返回的 `task_id` 为 Celery ID，`db_task_id` 为系统内 `Task` 表主键。前端如需轮询状态，请使用 `db_task_id` 调用任务查询接口。

---

## 项目管理（Projects）

### 创建项目
- **Method / Path**：`POST /api/projects`
- **说明**：新建翻译项目并初始化元数据，`project_id` 为后续任务主键。
- **请求体**：
  ```json
  {
    "name": "狼人传奇",
    "author": "作者名",
    "genre": "玄幻",
    "description": "项目描述",
    "source_language": "zh",
    "target_languages": ["en", "de"],
    "document_file": "storage/uploads/novel.docx",
    "notes": "可选备注"
  }
  ```
- **成功响应示例**：
  ```json
  {
    "result": true,
    "message": "项目创建成功",
    "data": {
      "id": "a2632969-0650-4e48-ab64-4168e7f0f4bd",
      "name": "狼人传奇",
      "genre": "玄幻",
      "status": "created",
      "source_language": "zh",
      "target_languages": ["en", "de"],
      "document_file": "storage/uploads/novel.docx",
      "created_at": "2025-01-18T10:00:00+08:00",
      "updated_at": "2025-01-18T10:00:00+08:00"
    }
  }
  ```
- **常见错误**：`UNSUPPORTED_LANGUAGE`（目标语言数组为空）。

### 获取项目列表
- **Method / Path**：`GET /api/projects`
- **查询参数**：
  - `page`（默认 1）
  - `limit`（默认 20，最大 100）
  - `status`：按 `ProjectStatus` 过滤
  - `genre`：按小说类型过滤
- **响应示例**：
  ```json
  {
    "result": true,
    "data": {
      "items": [
        {"id": "a263...f4bd", "name": "狼人传奇", "status": "knowledge_approved", "created_at": "2025-01-15T09:00:00+08:00"}
      ],
      "total": 1,
      "page": 1,
      "limit": 20
    }
  }
  ```

### 获取 / 更新 / 删除项目
- **Path**：`/api/projects/{project_id}`
- **GET**：返回完整项目详情（含 `world_views`、`chapter_count`、`notes` 等）。
- **PUT**：部分更新，支持字段参见 `ProjectUpdateRequest`（所有字段可选）。状态字段仅允许取 `ProjectStatus` 中的值。
- **DELETE**：删除项目（彻底移除）。
- **404 错误**：`PROJECT_NOT_FOUND`。

---

## 章节管理（Chapters）

### 获取项目章节列表
- **Method / Path**：`GET /api/projects/{project_id}/chapters`
- **查询参数**：`page`（默认 1）、`limit`（默认 20，最大 100）。
- **响应数据**：`items` 内含 `id`、`chapter_number`、`title`、`summary`、`word_count`、`created_at`。
- **错误**：项目不存在时返回 `PROJECT_NOT_FOUND`（404）。

### 获取章节详情
- **Method / Path**：`GET /api/chapters/{chapter_id}`
- **说明**：返回章节正文、摘要、字数及已存翻译列表：
  ```json
  {
    "id": 12,
    "project_id": "a263...",
    "chapter_number": 3,
    "title": "第三章",
    "original_text": "原文...",
    "summary": "摘要...",
    "translations": [
      {"id": 501, "target_language": "en", "status": "completed", "translated_text": "English text..."}
    ]
  }
  ```
- **错误**：`CHAPTER_NOT_FOUND`（404）。

### 更新章节
- **Method / Path**：`PUT /api/chapters/{chapter_id}`
- **请求体**：任意组合的 `title`、`summary`、`original_text`。
- **行为**：
  - 更新 `original_text` 时自动重算 `word_count`。
  - 响应返回更新后的完整章节信息。

---

## 翻译管理（Translations）

### 列出章节翻译
- **Method / Path**：`GET /api/chapters/{chapter_id}/translations`
- **返回**：按 `target_language` 排序的翻译条目；每项包含 `id`、`target_language`、`status`、`created_at`、`updated_at`。

### 查询翻译详情
- **Method / Path**：`GET /api/translations/{translation_id}`
- **返回字段**：`first_round_translation`、`optimized_translation`、`translated_text`、`translation_model`、`status`、`notes`。

### 更新翻译记录
- **Method / Path**：`PUT /api/translations/{translation_id}`
- **可更新字段**：`translated_text`、`status`、`notes`、`first_round_translation`、`optimized_translation`、`translation_model`。
- **校验**：`status` 仅能取 `pending/completed/failed`，否则返回 `TRANSLATION_QUALITY_FAILED`。

---

## 角色 / 术语 / 规则管理

所有接口共享相同模式：项目下列表与创建、单条更新与删除。字段见对应请求体模型。

### 角色（Characters）
- **列出角色**：`GET /api/projects/{project_id}/characters`，支持 `page` / `limit`。
- **创建角色**：`POST /api/projects/{project_id}/characters`
  ```json
  {"name": "主角", "translation": "Hero", "first_appearance_chapter": 1, "notes": "男主"}
  ```
- **更新 / 删除**：`PUT` / `DELETE /api/characters/{character_id}`。

### 术语（Terminologies）
- **列表**：`GET /api/projects/{project_id}/terminologies`
- **创建**：`POST /api/projects/{project_id}/terminologies`
- **更新 / 删除**：`/api/terminologies/{terminology_id}`。

### 翻译规则（Rules）
- **列表**：`GET /api/projects/{project_id}/rules`
- **创建**：`POST /api/projects/{project_id}/rules`
- **更新 / 删除**：`/api/rules/{rule_id}`。

所有列表端点若项目不存在均返回 `PROJECT_NOT_FOUND`。

---

## 导出管理（Exports）

### 查询项目导出文件
- **Method / Path**：`GET /api/exports/{project_id}`
- **说明**：扫描 `storage/exports/` 与 `exports/` 目录下符合 `{project_id}_*.docx` 的文件。
- **返回示例**：
  ```json
  {
    "result": true,
    "data": {
      "exports": [
        {
          "language": "en",
          "file_path": "storage/exports/a263..._en.docx",
          "file_size": 245760,
          "created_at": "2025-01-18T11:30:00+08:00"
        }
      ]
    }
  }
  ```

---

## 任务查询（Task Query）

### 列表
- **Method / Path**：`GET /api/tasks`
- **查询参数**：
  - `project_id`（可选）
  - `status`（可选）
  - `page`（默认 1）
  - `limit`（默认 20，最大 100）
- **返回项**：每条任务包含 `id`、`project_id`、`task_type`、`status`、`progress`（浮点 0–100）、`metadata`、`created_at`、`updated_at`。

### 详情
- **Method / Path**：`GET /api/tasks/{task_id}`
- **说明**：返回单条任务的同样字段。若不存在返回 `TASK_NOT_FOUND`（404）。

`metadata.result` 字段在任务成功时写入核心执行结果；错误时包含 `error_details`、`progress_message` 等。

---

## 异步任务触发（Task Triggers）

请求成功后即刻返回 Celery 任务信息，业务处理在后台进行。前端通常需要：
1. 调用触发接口获取 `db_task_id`。
2. 轮询 `GET /api/tasks/{db_task_id}` 获取进度与结果。

### 1. 文档解析
- **Path**：`POST /api/tasks/document/process`
- **请求体**：`{"project_id": "..."}`
- **说明**：校验项目是否存在、原始文档是否可读，然后将任务放入 `document_processing` 队列。
- **响应数据**：
  ```json
  {
    "task_id": "celery-uuid",
    "db_task_id": 101,
    "project_id": "a263...",
    "message": "文档处理任务已启动"
  }
  ```
- **错误**：`PROJECT_NOT_FOUND`、`TASK_ALREADY_RUNNING`、`FILE_NOT_FOUND`。

### 2. 世界观提取
- **Path**：`POST /api/tasks/knowledge/worldview`
- **请求体**：
  ```json
  {
    "project_id": "a263...",
    "metadata": {
      "ai_model": "gpt-5-mini",
      "temperature": 0.3,
      "force_re_extract": false,
      "cache_enabled": true
    }
  }
  ```
- **说明**：进入 `knowledge_extraction` 队列，进度回调写入 `metadata.progress_message`。
- **错误**：`PROJECT_NOT_FOUND`、`TASK_ALREADY_RUNNING`。

### 3. 章节摘要 / 人物提取
- **Path**：`POST /api/tasks/knowledge/chapters`
- **请求体**：与世界观类似，`metadata.chapter_ids` 可选，为 `int` 数组，不提供则全量处理。
- **额外响应字段**：`chapter_count`（若传入章节列表）。

### 4. 中译英翻译
- **Path**：`POST /api/tasks/translate/chinese-to-english`
- **请求体**：
  ```json
  {
    "project_id": "a263...",
    "chapter_ids": [1, 2, 3],
    "options": {
      "ai_model": "gpt-5-mini",
      "temperature": 0.7,
      "enable_optimization": true
    }
  }
  ```
- **前置条件**：项目状态须为 `knowledge_approved`，否则返回 `INVALID_PROJECT_STATUS`。
- **响应数据**：返回 `chapter_count` 与提示语 `中译英翻译任务已启动，将处理 X 个章节`。
- **其他错误**：`INVALID_CHAPTER_IDS`、`TASK_ALREADY_RUNNING`。

### 5. 英译多语种翻译
- **Path**：`POST /api/tasks/translate/english-to-multilingual`
- **请求体**：同上，需额外指定 `target_language`（支持 `de/fr/it/es/pt`）。
- **前置条件**：
  - 若 `project.source_language == "en"`，项目状态允许 `document_processed` 及以后。
  - 其他语言项目需 `knowledge_approved`。
- **并发保护**：同一 `target_language` 正在运行时返回 `TASK_ALREADY_RUNNING`。

### 6. 翻译结果导出
- **Path**：`POST /api/tasks/export/translations`
- **请求体**：
  ```json
  {
    "project_id": "a263...",
    "metadata": {
      "target_languages": ["en", "de"],
      "output_dir": "storage/exports"
    }
  }
  ```
- **说明**：将翻译内容导出为 Word 文档，生成的文件可通过 `GET /api/exports/{project_id}` 查询。
- **错误**：`UNSUPPORTED_LANGUAGE`（目标语言数组为空）、`TASK_ALREADY_RUNNING`。

> 提示：所有任务触发接口在返回 200/201 时统一包裹在 `success_response` 内，外层 `result` 字段为 `true`。

---

## 系统健康检查
- `GET /`：返回 `{ "message": "小说翻译系统API", "version": "1.0.0", "status": "运行中" }`。
- `GET /health`：返回 `{ "status": "healthy", "database": "connected" }`（仅代表 FastAPI 进程可用，未做深度探测）。

---

## 集成建议
1. **错误处理**：根据 `error_code` 做精细化提示；落盘 Celery 报错会写入 `metadata.error_details`，后端可透传用于调试。
2. **任务轮询**：建议 3–5 秒轮询一次 `GET /api/tasks/{db_task_id}`，直到 `status` 为 `completed/failed`。
3. **分页**：未带分页参数时均有默认值，前端应在 UI 层做页码保护避免 1 以下或超过最大 `limit`。
4. **静态文件访问**：导出文件保存于后端文件系统，默认需通过后端网关以静态资源形式提供下载链接。
5. **后续扩展**：如需新增任务类型，请参考 `AGENTS.md` 中的贡献指南并保持 OpenAPI 同步。

