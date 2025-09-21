"""项目API集成测试"""

import asyncio
import os
import unittest

from fastapi.testclient import TestClient
from tortoise import Tortoise

# 使用内存数据库运行测试
os.environ.setdefault("DATABASE_URL", "sqlite://:memory:")

from app.main import app  # noqa: E402  pylint: disable=wrong-import-position
from app.models.enums import ProjectStatus  # noqa: E402  pylint: disable=wrong-import-position


class ProjectApiTestCase(unittest.TestCase):
    """验证项目API的基本读写流程"""

    @classmethod
    def setUpClass(cls) -> None:
        cls._client_ctx = TestClient(app)
        cls.client = cls._client_ctx.__enter__()
        asyncio.run(Tortoise.generate_schemas())

    @classmethod
    def tearDownClass(cls) -> None:
        asyncio.run(Tortoise._drop_databases())
        cls._client_ctx.__exit__(None, None, None)

    def test_project_crud_flow(self) -> None:
        payload = {
            "name": "测试项目",
            "author": "作者甲",
            "genre": "玄幻",
            "description": "测试用项目",
            "source_language": "zh",
            "target_languages": ["en", "de"],
            "document_file": None,
        }

        response = self.client.post("/api/projects", json=payload)
        self.assertEqual(response.status_code, 201)
        created = response.json()
        self.assertTrue(created["result"])
        project_id = created["data"]["id"]
        self.assertEqual(created["data"]["status"], ProjectStatus.CREATED.value)

        response = self.client.get("/api/projects")
        self.assertEqual(response.status_code, 200)
        listing = response.json()
        self.assertEqual(listing["data"]["total"], 1)
        self.assertEqual(listing["data"]["items"][0]["id"], project_id)

        response = self.client.get(f"/api/projects/{project_id}")
        self.assertEqual(response.status_code, 200)
        detail = response.json()
        self.assertEqual(detail["data"]["name"], "测试项目")

        update_payload = {"status": ProjectStatus.DOCUMENT_PROCESSED.value, "word_count": 1000}
        response = self.client.put(f"/api/projects/{project_id}", json=update_payload)
        self.assertEqual(response.status_code, 200)
        updated = response.json()
        self.assertEqual(updated["data"]["status"], ProjectStatus.DOCUMENT_PROCESSED.value)
        self.assertEqual(updated["data"]["word_count"], 1000)

        response = self.client.delete(f"/api/projects/{project_id}")
        self.assertEqual(response.status_code, 200)
        deleted = response.json()
        self.assertTrue(deleted["result"])

        response = self.client.get("/api/projects")
        self.assertEqual(response.status_code, 200)
        after_delete = response.json()
        self.assertEqual(after_delete["data"]["total"], 0)

    def test_update_project_invalid_status(self) -> None:
        payload = {
            "name": "非法状态测试项目",
            "author": "作者乙",
            "genre": "科幻",
            "description": "用于验证状态校验",
            "source_language": "zh",
            "target_languages": ["en"],
            "document_file": None,
        }

        response = self.client.post("/api/projects", json=payload)
        self.assertEqual(response.status_code, 201)
        project_id = response.json()["data"]["id"]

        invalid_update = {"status": "invalid_status_code"}
        response = self.client.put(f"/api/projects/{project_id}", json=invalid_update)
        self.assertEqual(response.status_code, 400)
        body = response.json()
        self.assertFalse(body["result"])
        self.assertEqual(body["error_code"], "INVALID_PROJECT_STATUS")


if __name__ == "__main__":
    unittest.main()
