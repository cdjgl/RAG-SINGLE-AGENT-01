"""API 层集成测试。"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.api.server import app


def test_api_health_and_tools():
    with TestClient(app) as client:
        response = client.get("/healthz")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["tools"] >= 4

        tools = client.get("/tools").json()
        names = {item["name"] for item in tools}
        assert "calculator" in names
        assert "skill__hello" in names
        assert any(name.startswith("mcp__") for name in names)

        assert client.get("/").status_code == 200


def test_api_chat():
    with TestClient(app) as client:
        response = client.post(
            "/chat",
            json={"message": "你好", "session_id": "api-test"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["answer"]
        assert data["session_id"] == "api-test"
        assert isinstance(data["sources"], list)


def test_api_regenerate():
    with TestClient(app) as client:
        first = client.post(
            "/chat",
            json={"message": "报销审核需要多久？", "session_id": "api-regen"},
        )
        assert first.status_code == 200

        second = client.post(
            "/chat/regenerate",
            json={
                "session_id": "api-regen",
                "message": "远程办公怎么申请？",
                "keep": 0,
            },
        )
        assert second.status_code == 200
        assert "远程办公" in second.json()["answer"]
