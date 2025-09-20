# Repository Guidelines

- 使用简体中文反馈信息
- 使用 uv run 方式运行程序
- 运行 FastAPI 服务: uv run uvicorn app.main:app --reload

## Project Structure & Module Organization

The API service starts in `app/main.py`, loading config from `app/config.py` and database bindings in `app/database.py`. HTTP routes live under `app/api/`, while domain models are defined in `app/models/` for Tortoise-ORM. Celery orchestration sits in `app/tasks/` with reusable processors under `app/tasks/core/`. Supporting scripts are in `scripts/`, persistent artifacts land in `storage/`, and integration-focused checks reside in `test/`. Use `env.example` as the template for `.env` secrets.

## Build, Test, and Development Commands

Install dependencies with `uv sync` after creating your virtualenv (`uv venv` or `python -m venv .venv`). Initialize schema via `uv run scripts/init_database.py` and seed prompt templates using `uv run scripts/init_prompts.py`. Launch the API locally with `uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload`. Background processing requires `celery -A app.tasks.celery_app worker --loglevel=info` and optionally `celery -A app.tasks.celery_app beat --loglevel=info` when scheduling tasks. Run all automated checks with `uv run pytest test/`.

## Coding Style & Naming Conventions

Target Python 3.12, 4-space indentation, and explicit type hints for new public functions. Follow FastAPI async patterns (`async def` endpoints) and keep business logic thin inside route handlers. Modules, classes, and functions use English snake_case or PascalCase while inline comments remain in Chinese to match the existing codebase. Keep templates and prompt names descriptive, e.g., `novel_worldview.jinja`. Format imports using the standard library / third party / local order.

## Testing Guidelines

Tests live in `test/` and mirror the processor names (`test_worldview_extraction.py`, etc.). Use pytest-style async tests (`pytest.mark.asyncio`) and fast fixtures that avoid real network calls; mock AI clients through `app.openai`. Prefer naming tests after behavior (`test_process_document_handles_empty_sections`). Ensure critical workflows—document ingestion, translation, export—are covered before submitting.

## Commit & Pull Request Guidelines

Existing commits are terse and scope-prefixed (`core`, `core/exports`, `Pod`); follow that pattern by starting messages with the touched module and a short noun. Group related changes per commit, reference issues in the body if applicable, and keep messages under ~60 characters. Pull requests should include a short summary, testing notes (`uv run pytest test/`), screenshots for new API responses when practical, and links to product requirements or task trackers.

## Security & Configuration Tips

Never commit `.env`; copy from `env.example` and fill `DATABASE_URL`, `OPENAI_API_KEY`, and `REDIS_URL` locally. Store generated documents in `storage/` only when scrubbed of sensitive inputs. Rotate API keys regularly and prefer environment variables over hard-coded secrets in tests or scripts.
