# AI 小说翻译系统 API 文档

## 概述

本文档描述了 AI 小说翻译系统的 RESTful API 接口，包括数据模型的 CRUD 操作和异步任务调用接口。

## 基础信息

- **Base URL**: `http://localhost:8000/api`
- **Content-Type**: `application/json`
- **认证方式**: 暂不需要

## 响应格式

### 成功响应

```json
{
  "result": true,
  "data": {},
  "message": "操作成功"
}
```

### 错误响应

```json
{
  "result": false,
  "error_code": "ERROR_CODE",
  "error_message": "错误描述",
  "details": {}
}
```

---

## 数据模型 CRUD 接口

### 1. 项目管理 (Projects)

#### 1.1 创建项目

```http
POST /api/projects
Content-Type: application/json

{
    "name": "小说项目名称",
    "author": "作者名",
    "genre": "玄幻",
    "description": "项目描述",
    "source_language": "zh",
    "target_languages": ["en", "de", "fr"],
    "document_file": "/path/to/document.txt"
}
```

**响应**:

```json
{
  "result": true,
  "data": {
    "id": "7fde9d49-6971-4172-80f6-be2bc5d61ef4",
    "name": "小说项目名称",
    "author": "作者名",
    "genre": "玄幻",
    "description": "项目描述",
    "status": "created",
    "source_language": "zh",
    "target_languages": ["en", "de", "fr"],
    "document_file": "/path/to/document.txt",
    "word_count": null,
    "chapter_count": null,
    "world_views": null,
    "notes": null,
    "created_at": "2025-01-15T10:00:00Z",
    "updated_at": "2025-01-15T10:00:00Z"
  }
}
```

#### 1.2 获取项目列表

```http
GET /api/projects?page=1&limit=20&status=created&genre=玄幻
```

**响应**:

```json
{
  "result": true,
  "data": {
    "items": [
      {
        "id": "7fde9d49-6971-4172-80f6-be2bc5d61ef4",
        "name": "小说项目名称",
        "status": "created",
        "created_at": "2025-01-15T10:00:00Z"
      }
    ],
    "total": 1,
    "page": 1,
    "limit": 20
  }
}
```

#### 1.3 获取项目详情

```http
GET /api/projects/{project_id}
```

#### 1.4 更新项目

```http
PUT /api/projects/{project_id}
Content-Type: application/json

{
    "name": "更新后的项目名称",
    "status": "document_processed",
    "world_views": {
        "background": "故事背景",
        "magic_system": "魔法系统"
    }
}
```

#### 1.5 删除项目

```http
DELETE /api/projects/{project_id}
```

---

### 2. 章节管理 (Chapters)

#### 2.1 获取项目章节列表

```http
GET /api/projects/{project_id}/chapters?page=1&limit=20
```

**响应**:

```json
{
  "result": true,
  "data": {
    "items": [
      {
        "id": 1,
        "chapter_number": 1,
        "title": "第一章 开始",
        "word_count": 3000,
        "summary": "章节概要",
        "created_at": "2025-01-15T10:00:00Z"
      }
    ],
    "total": 15,
    "page": 1,
    "limit": 20
  }
}
```

#### 2.2 获取章节详情

```http
GET /api/chapters/{chapter_id}
```

**响应**:

```json
{
  "result": true,
  "data": {
    "id": 1,
    "project_id": "7fde9d49-6971-4172-80f6-be2bc5d61ef4",
    "chapter_number": 1,
    "title": "第一章 开始",
    "original_text": "章节原文内容...",
    "summary": "章节概要",
    "word_count": 3000,
    "translations": [
      {
        "id": 1,
        "target_language": "en",
        "status": "completed",
        "translated_text": "Translated content..."
      }
    ]
  }
}
```

#### 2.3 更新章节

```http
PUT /api/chapters/{chapter_id}
Content-Type: application/json

{
    "title": "第一章 新的开始",
    "summary": "更新后的章节概要",
    "original_text": "更新后的章节内容"
}
```

---

### 3. 翻译管理 (Translations)

#### 3.1 获取章节翻译列表

```http
GET /api/chapters/{chapter_id}/translations
```

#### 3.2 获取翻译详情

```http
GET /api/translations/{translation_id}
```

**响应**:

```json
{
  "result": true,
  "data": {
    "id": 1,
    "chapter_id": 1,
    "target_language": "en",
    "first_round_translation": "First round translation...",
    "optimized_translation": "Optimized translation...",
    "translated_text": "Final translation...",
    "translation_model": "gpt-5-mini",
    "status": "completed",
    "notes": null,
    "created_at": "2025-01-15T10:00:00Z",
    "updated_at": "2025-01-15T10:30:00Z"
  }
}
```

#### 3.3 更新翻译

```http
PUT /api/translations/{translation_id}
Content-Type: application/json

{
	  "translated_text": "翻译内容",
    "status": "completed",
    "notes": "翻译审核通过"
}
```

---

### 4. 角色管理 (Characters)

#### 4.1 获取项目角色列表

```http
GET /api/projects/{project_id}/characters?page=1&limit=50
```

#### 4.2 创建角色

```http
POST /api/projects/{project_id}/characters
Content-Type: application/json

{
    "name": "主角名",
    "translation": "Protagonist Name",
    "first_appearance_chapter": 1,
    "notes": "主要角色"
}
```

#### 4.3 更新角色

```http
PUT /api/characters/{character_id}
Content-Type: application/json

{
    "translation": "Updated Name",
    "notes": "更新后的备注"
}
```

#### 4.4 删除角色

```http
DELETE /api/characters/{character_id}
```

---

### 5. 术语管理 (Terminologies)

#### 5.1 获取项目术语列表

```http
GET /api/projects/{project_id}/terminologies?page=1&limit=50
```

#### 5.2 创建术语

```http
POST /api/projects/{project_id}/terminologies
Content-Type: application/json

{
    "term": "灵力",
    "translation": "Spiritual Power",
    "description": "修炼者的能量来源",
    "notes": "核心概念"
}
```

#### 5.3 更新术语

```http
PUT /api/terminologies/{terminology_id}
Content-Type: application/json

{
    "term": "灵力",
    "translation": "Spiritual Energy",
    "description": "修炼者体内的能量，用于施展法术",
    "notes": "核心概念，贯穿全文"
}
```

#### 5.4 删除术语

```http
DELETE /api/terminologies/{terminology_id}
```

---

### 6. 规则管理 (Rules)

#### 6.1 获取项目规则列表

```http
GET /api/projects/{project_id}/rules
```

#### 6.2 创建规则

```http
POST /api/projects/{project_id}/rules
Content-Type: application/json

{
    "name": "修炼境界",
    "translation": "Cultivation Realms",
    "description": "境界等级的翻译规则"
}
```

#### 6.3 更新规则

```http
PUT /api/rules/{rule_id}
Content-Type: application/json

{
    "name": "修炼境界",
    "translation": "Cultivation Realms",
    "description": "境界等级的翻译规则，包括筑基、金丹、元婴等"
}
```

#### 6.4 删除规则

```http
DELETE /api/rules/{rule_id}
```

---

## 异步任务调用接口

### 1. 任务管理

#### 1.1 获取任务列表

```http
GET /api/tasks?project_id={project_id}&status=processing&page=1&limit=20
```

**响应**:

```json
{
  "result": true,
  "data": {
    "items": [
      {
        "id": 123,
        "project_id": "7fde9d49-6971-4172-80f6-be2bc5d61ef4",
        "task_type": "chapter_summary_and_characters_extraction",
        "status": "processing",
        "progress": 45.5,
        "metadata": {
          "ai_model": "gpt-5-mini",
          "progress_message": "正在处理第3章..."
        },
        "created_at": "2025-01-15T10:00:00Z",
        "updated_at": "2025-01-15T10:05:00Z"
      }
    ],
    "total": 1,
    "page": 1,
    "limit": 20
  }
}
```

#### 1.2 获取任务详情

```http
GET /api/tasks/{task_id}
```

---

### 2. 文档处理任务

#### 2.1 启动文档处理

```http
POST /api/tasks/document/process
Content-Type: application/json

{
    "project_id": "7fde9d49-6971-4172-80f6-be2bc5d61ef4"
}
```

**响应**:

```json
{
  "result": true,
  "data": {
    "task_id": "celery-task-uuid",
    "db_task_id": 123,
    "project_id": "7fde9d49-6971-4172-80f6-be2bc5d61ef4",
    "message": "文档处理任务已启动"
  }
}
```

---

### 3. 知识库提取任务

#### 3.1 提取世界观

```http
POST /api/tasks/knowledge/worldview
Content-Type: application/json

{
    "project_id": "7fde9d49-6971-4172-80f6-be2bc5d61ef4",
    "metadata": {
        "ai_model": "gpt-5-mini",
        "temperature": 0.3,
        "force_re_extract": false,
        "cache_enabled": true
    }
}
```

#### 3.2 提取章节摘要和角色术语 (支持 1 个或多个章节)

```http
POST /api/tasks/knowledge/chapters
Content-Type: application/json

{
    "project_id": "7fde9d49-6971-4172-80f6-be2bc5d61ef4",
    "metadata": {
        "ai_model": "gpt-5-mini",
        "temperature": 0.3,
        "force_re_extract": false,
        "cache_enabled": true,
        "chapter_ids": [1, 2, 3, 4, 5]  // 指定章节，支持1个或多个
    }
}
```

---

### 4. 翻译任务

#### 4.1 中译英翻译 (支持单个或多个章节)

```http
POST /api/tasks/translate/chinese-to-english
Content-Type: application/json

{
    "project_id": "7fde9d49-6971-4172-80f6-be2bc5d61ef4",
    "chapter_ids": [1, 2, 3, 4, 5],  // 指定章节，支持1个或多个
    "options": {
        "ai_model": "gpt-5-mini",
        "temperature": 0.7,
        "enable_optimization": true
    }
}
```

**响应**:

```json
{
  "result": true,
  "data": {
    "task_id": "celery-task-uuid",
    "db_task_id": 124,
    "project_id": "7fde9d49-6971-4172-80f6-be2bc5d61ef4",
    "chapter_count": 5,
    "message": "中译英翻译任务已启动，将处理 5 个章节"
  }
}
```

#### 4.2 英译多语种翻译 (支持单个或多个章节)

```http
POST /api/tasks/translate/english-to-multilingual
Content-Type: application/json

{
    "project_id": "da221921-78c9-4d19-a061-a8d5ff2cb550",
    "chapter_ids": [1, 2, 3],  // 指定章节，支持1个或多个
    "target_language": "de",   // 目标语言: de, fr, es, it, pt
    "options": {
        "ai_model": "gpt-5-mini",
        "temperature": 0.7,
        "enable_optimization": true
    }
}
```

---

### 5. 导出任务

#### 5.1 导出翻译文档

```http
POST /api/tasks/export/translations
Content-Type: application/json

{
    "project_id": "7fde9d49-6971-4172-80f6-be2bc5d61ef4",
    "metadata": {
        "target_languages": ["en", "de", "fr"],
        "output_dir": "storage/exports"
    }
}
```

#### 5.3 获取导出文件列表

```http
GET /api/exports/{project_id}
```

**响应**:

```json
{
  "result": true,
  "data": {
    "exports": [
      {
        "language": "en",
        "file_path": "storage/exports/project_en.docx",
        "file_size": 1024000,
        "created_at": "2025-01-15T12:00:00Z"
      },
      {
        "language": "de",
        "file_path": "storage/exports/project_de.docx",
        "file_size": 1056000,
        "created_at": "2025-01-15T12:30:00Z"
      }
    ]
  }
}
```

---

---

## 错误码说明

| 错误码                       | 说明                   |
| ---------------------------- | ---------------------- |
| `PROJECT_NOT_FOUND`          | 项目不存在             |
| `CHAPTER_NOT_FOUND`          | 章节不存在             |
| `INVALID_PROJECT_STATUS`     | 项目状态不允许此操作   |
| `TASK_ALREADY_RUNNING`       | 相同类型的任务正在运行 |
| `TRANSLATION_QUALITY_FAILED` | 翻译质量检查失败       |
| `UNSUPPORTED_LANGUAGE`       | 不支持的目标语言       |
| `INVALID_CHAPTER_IDS`        | 无效的章节 ID 列表     |
| `AI_SERVICE_ERROR`           | AI 服务调用失败        |
| `DATABASE_ERROR`             | 数据库操作失败         |
| `FILE_NOT_FOUND`             | 文件不存在             |
| `EXPORT_FAILED`              | 导出失败               |

---

## 业务流程示例

### 1. 中文小说翻译完整流程

```bash
# 1. 创建项目
POST /api/projects

# 2. 处理文档
POST /api/tasks/document/process

# 3. 提取世界观
POST /api/tasks/knowledge/worldview

# 4. 提取章节信息（支持批量）
POST /api/tasks/knowledge/chapters
{
    "chapter_ids": [1, 2, 3, 4, 5]  # 处理前5章
}

# 5. 人工审核角色和术语
PUT /api/characters/{id}
PUT /api/terminologies/{id}

# 6. 批量中译英翻译
POST /api/tasks/translate/chinese-to-english
{
    "chapter_ids": [1, 2, 3, 4, 5]  # 翻译前5章
}

# 7. 批量英译多语种
POST /api/tasks/translate/batch-multilingual
{
    "chapter_ids": [1, 2, 3, 4, 5],
    "target_languages": ["de", "fr", "es"]
}

# 8. 导出文档
POST /api/tasks/export/translations
```

### 2. 英文小说翻译流程

```bash
# 1. 创建英文项目
POST /api/projects
{
    "source_language": "en",
    "target_languages": ["de", "fr", "es"]
}

# 2. 处理文档
POST /api/tasks/document/process

# 3. 直接多语种翻译（支持批量）
POST /api/tasks/translate/english-to-multilingual
{
    "chapter_ids": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],  # 批量处理10章
    "target_language": "de"
}

# 4. 导出文档
POST /api/tasks/export/translations
```

### 支持的语言

- 源语言：中文(zh)、英文(en)
- 目标语言：英文(en)、德语(de)、法语(fr)、西班牙语(es)、意大利语(it)、葡萄牙语(pt)
