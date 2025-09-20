# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

这是一个基于 Python 的 AI 小说翻译任务队列系统，主要功能包括：

- 中文小说翻译成英文（7 步流程）
- 英文小说翻译成小语种（3 步流程）
- 基于 AI 的世界观、角色、术语提取和翻译规则管理

## 技术架构

- **Web 框架**: FastAPI (异步 Web 应用)
- **任务队列**: Celery (异步任务处理)
- **数据库**: MySQL + Tortoise-ORM (异步 ORM)
- **缓存/消息代理**: Redis
- **AI 服务**: OpenRouter API (兼容 OpenAI SDK)
- **模板引擎**: Jinja2 (AI 提示词模板)
- **包管理**: uv (Python 包管理器)

## 常用开发命令

### 环境准备

```bash
# 激活虚拟环境
source .venv/bin/activate

# 安装依赖
uv sync
```

### 数据库管理

```bash
# 初始化数据库表结构
python scripts/init_database.py

# 初始化提示词模板
uv run scripts/init_prompts.py
```

### 应用启动

```bash
# 启动 FastAPI 服务器 (开发模式)
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# 启动 Celery Worker (异步任务处理)
celery -A app.tasks.celery_app worker --loglevel=info

# 启动 Celery Beat (定时任务调度器，如需要)
celery -A app.tasks.celery_app beat --loglevel=info
```

### 测试

```bash
# 运行单个测试脚本
uv run test/test_document_processor.py
uv run test/test_worldview_extraction.py
uv run test/test_chapter_extraction.py

# 运行所有测试（如果有测试框架）
uv run pytest test/
```

## 核心架构模式

### 分层架构

- **API Layer** (`app/api/`): FastAPI 路由定义，负责接收和响应 HTTP 请求
- **Service Layer** (`app/services/`): 业务逻辑封装，AI 服务调用
- **Model Layer** (`app/models/`): Tortoise-ORM 数据模型定义
- **Task Layer** (`app/tasks/`): Celery 异步任务处理
  - `core/` 子目录包含具体的翻译处理逻辑

### 关键设计模式

- **异步任务队列**: 长时间的 AI 翻译任务通过 Celery 异步处理
- **状态管理**: 任务状态通过数据库模型跟踪 (`models/task.py`)
- **配置管理**: 使用 pydantic-settings 进行环境配置 (`config.py`)
- **AI 服务抽象**: OpenAI 客户端封装在 `openai.py` 中，支持多种 AI 模型

### 翻译工作流

1. **中译英流程** (7 步):
   - 文档解析 → 世界观提取 → 章节分析 → 角色术语整理 → 人工审核 → AI 翻译 → 导出
2. **英译多语种流程** (3 步):
   - 文档解析 → AI 翻译 → 导出

### 数据模型关系

- **Project** (项目): 一对多关联 Chapter, Character, Terminology, Rule
- **Chapter** (章节): 包含原文和翻译结果
- **Translation** (翻译): 存储翻译的具体内容和状态
- **Task** (任务): 跟踪异步任务执行状态

## 开发约定

### 代码风格

- 所有注释使用中文
- 函数和类使用英文命名，注释详细说明功能
- 异步函数使用 `async/await` 语法

### 文件组织

- 新的 API 端点添加到 `app/api/` 对应模块
- 数据模型定义在 `app/models/` 中，继承 `BaseModel`
- 长时间运行的处理逻辑放在 `app/tasks/core/` 中
- 配置项统一在 `app/config.py` 中定义
- 测试代码统一放在 `test` 目录中

### 环境变量

主要配置通过 `.env` 文件管理：

- `DATABASE_URL`: MySQL 数据库连接
- `OPENAI_API_KEY`: AI 服务 API 密钥
- `REDIS_URL`: Redis 连接配置
