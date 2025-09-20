一个基于 Python 的 AI 小说翻译任务队列系统

## 核心技术栈

- Python 3.12 + uv
- Web 框架: FastAPI
- 异步任务队列: Celery
- 消息代理: Redis
- 数据库: MySQL + Tortoise-ORM
- AI 服务: OpenRouter API (兼容 OpenAI SDK)
- AI 提示词模板: Jinja2 (存放于数据库中)

## 中翻英流程（7 步）：

1. 上传中文原稿 → 文档处理
2. AI 整体阅读 → 获得世界观
3. AI 逐章阅读 → 获取概要、人物、术语
4. 汇总整理角色表和术语库
5. 人工审核（可添加翻译规则）
6. AI 逐章中翻英（两轮翻译）
7. 导出英文文档

## 英翻小语种流程（3 步）：

1. 上传英文原稿 → 文档处理
2. AI 逐章英翻小语种（两轮翻译）
3. 导出小语种文档

## 目录结构

```
app/
├── main.py                    # FastAPI应用入口点
├── config.py                  # 应用配置
├── database.py                # 数据库配置和管理模块
├── openai.py                  # AI 服务管理模块
├── models/                    # 数据模型层 (Tortoise-ORM)
│   ├── __init__.py           # 模型包初始化
│   ├── base.py               # 基础模型类
│   ├── enums.py              # 模型枚举定义
│   ├── project.py            # 项目模型
│   ├── chapter.py            # 章节模型
│   ├── translation.py        # 翻译结果模型
│   ├── task.py               # 任务状态模型
│   ├── prompt.py             # 提示词模板模型
│   ├── character.py          # 角色 (1对多)
│   ├── terminology.py        # 术语 (1对多)
│   └── rule.py               # 翻译规则 (1对多)
├── api/                      # API路由层
│   ├── __init__.py           # API包初始化
│   ├── routes.py             # 主路由配置
│   ├── projects.py           # 项目管理接口
│   ├── translations.py       # 翻译管理接口
│   ├── knowledge.py          # 知识库管理接口
│   ├── prompts.py            # 提示词管理接口
│   └── exports.py            # 导出管理接口
├── services/                 # 业务逻辑层
│   ├── __init__.py           # 服务包初始化
│   └── ai_service.py         # AI服务封装
├── tasks/                    # Celery异步任务
│   ├── __init__.py           # 任务包初始化
│   ├── celery_app.py         # Celery应用配置
│   ├── base_task.py          # 任务基类
│   ├── novel_tasks.py        # 小说翻译任务汇总
│   └── core/                 # 核心任务处理模块
│       ├── document_processor.py                    # 文档处理器
│       ├── document_exporter.py                     # 文档导出器
│       ├── mark_annotator.py                        # 文本标记注释器
│       ├── worldview_extraction.py                  # 世界观提取
│       ├── terminology_extraction.py                # 术语提取
│       ├── chapter_summary_and_characters_extraction.py  # 章节概要与角色提取
│       ├── chinese_to_english_translator.py         # 中英翻译器
│       └── english_to_multilingual_translator.py    # 英文多语种翻译器
└── utils/                    # 工具模块 (暂空)
```

## 支持语种

- `zh`: 中文（简体）
- `en`: 英文
- `de`: 德文
- `fr`: 法文
- `it`: 意大利文
- `es`: 西班牙文（西班牙）
- `pt`: 葡萄牙文（葡萄牙）
