from types import SimpleNamespace
from typing import List

import pytest

from app.core import document_exporter


class DummyTortoise:
    _inited: bool = False
    init_calls: int = 0
    close_calls: int = 0

    @classmethod
    async def init(cls, *args, **kwargs):
        cls._inited = True
        cls.init_calls += 1

    @classmethod
    async def close_connections(cls):
        cls._inited = False
        cls.close_calls += 1

    @classmethod
    def get_connection(cls, name="default"):
        if not cls._inited:
            raise KeyError("connection not initialized")
        return object()


@pytest.fixture(autouse=True)
def _reset_dummy_tortoise(monkeypatch):
    DummyTortoise._inited = False
    DummyTortoise.init_calls = 0
    DummyTortoise.close_calls = 0
    monkeypatch.setattr(document_exporter, "Tortoise", DummyTortoise)
    yield
    DummyTortoise._inited = False


@pytest.fixture
def exporter(monkeypatch, tmp_path):
    exporter = document_exporter.DocumentExporter()

    async def fake_get_project_data(self, project_id: str):
        project = SimpleNamespace(
            id=project_id,
            name="测试项目",
            author="作者",
            genre="玄幻",
            source_language="zh-CN",
        )
        return {"project": project, "chapters": [object(), object()]}

    async def fake_get_translation_data(self, project_id: str, target_language: str):
        return [SimpleNamespace(chapter_id="chapter-1", translated_text=f"内容 {target_language}")]

    async def fake_add_translation_content(self, doc, translations: List[SimpleNamespace], project_id: str):
        doc.add_paragraph("示例内容")

    def fake_save_document(self, doc, project, language, output_dir, filename=None):
        output_path = tmp_path / (filename or f"{project.id}_{language}.docx")
        output_path.write_text("dummy")
        return str(output_path)

    monkeypatch.setattr(document_exporter.DocumentExporter, "_get_project_data", fake_get_project_data)
    monkeypatch.setattr(document_exporter.DocumentExporter, "_get_translation_data", fake_get_translation_data)
    monkeypatch.setattr(document_exporter.DocumentExporter, "_add_translation_content", fake_add_translation_content)
    monkeypatch.setattr(document_exporter.DocumentExporter, "_save_document", fake_save_document)

    return exporter


@pytest.mark.asyncio
async def test_export_initializes_and_closes_when_not_inited(exporter, tmp_path):
    DummyTortoise._inited = False

    result = await exporter.export_project_translation("project-1", target_language="en", output_dir=str(tmp_path))

    assert result.success is True
    assert DummyTortoise.init_calls == 1
    assert DummyTortoise.close_calls == 1


@pytest.mark.asyncio
async def test_export_reuses_existing_connection_without_closing(exporter, tmp_path):
    DummyTortoise._inited = True

    result = await exporter.export_multiple_languages("project-1", ["en", "fr"], output_dir=str(tmp_path))

    assert len(result) == 2
    assert DummyTortoise.init_calls == 0
    assert DummyTortoise.close_calls == 0
    assert DummyTortoise._inited is True
