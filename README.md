# Novel Translation Task System

FastAPI、Celery 和 Redis 驱动的小说翻译工作流。系统负责从原稿解析、知识抽取，到中译英与多语种翻译以及导出结果的整条流水线。所有业务实体与任务状态存储在 MySQL 中，通过统一的 REST API 和后台任务处理器协作完成批量作业。

## 核心特性
- 文档切分、世界观与章节知识抽取的异步任务管线
- 基于 OpenRouter(OpenAI 兼容 SDK) 的多阶段翻译与优化
- Celery 队列按业务分类：文档处理、知识抽取、翻译、导出
- 任务/项目/章节等实体均由 Tortoise ORM 管理，支持状态追踪与审计
- 随附 `API.md`、`CORE_AND_TASKS.md`、`AGENTS.md` 三份维护文档，方便扩展

## 项目结构
- `app/`：FastAPI 应用、API 路由、任务定义与核心业务模块
- `scripts/`：API、Worker、系统级启停脚本
- `storage/`：日志与导出文件默认路径
- `test/`：Pytest 测试用例
- `API.md`：接口协议
- `CORE_AND_TASKS.md`：核心流程与任务说明
- `AGENTS.md`：贡献者指南

## 环境要求
- Python 3.12 (推荐使用仓库根目录下的 `.venv`)
- MySQL 8.x，Redis 6.x
- 建议安装 [uv](https://github.com/astral-sh/uv) 以加速依赖安装

## 快速开始
1. 复制环境变量模板：`cp env.example .env`
2. 安装依赖：`uv sync`（或激活虚拟环境后执行 `pip install -r requirements` 替代方案）
3. 运行数据库迁移或初始化脚本（如有需要，自行在 `scripts/` 目录补充）
4. 启动全套服务：`python scripts/run_system.py start`；生产模式追加 `--prod`
5. 分别启动组件：
   - API：`python scripts/run_api.py start`
   - Celery Worker：`python scripts/run_worker.py start`
6. 查看状态或日志：`python scripts/run_system.py status|logs`

系统启动后，可访问 `http://127.0.0.1:8000/docs` 查看交互式接口文档。所有任务触发入口位于 `/api/tasks/...` 路径，详见 `API.md`。

## 任务流水概览
1. `/api/tasks/document/process`：解析原稿，生成章节
2. `/api/tasks/knowledge/worldview`：抽取世界观
3. `/api/tasks/knowledge/chapters`：章节摘要与角色/术语提取
4. `/api/tasks/translate/chinese-to-english`：章节中译英
5. `/api/tasks/translate/english-to-multilingual`：英文译多语种
6. `/api/tasks/export/translations`：导出 Word

每个触发接口都会创建一条 `Task` 记录，Celery Worker 在 `app/tasks/novel_tasks.py` 中完成实际执行，并通过 `NovelProcessingTask.update_progress` 更新数据库进度与日志。

## 测试与质量
- 运行所有测试：`pytest`
- 核心任务的契约与输出版式请参考 `CORE_AND_TASKS.md`
- 新增业务逻辑请补充 test/ 目录下的用例，并确保 Celery/数据库依赖被妥善模拟

## 附加资料
- `scripts/run_system.py` 支持一键启停、日志查看与环境检查
- 生产部署建议使用进程管理工具（如 Supervisor 或 systemd）包装上述脚本
- 若需扩展 AI 模型或新的任务类型，请按 `AGENTS.md` 指南更新路由、任务与核心模块

