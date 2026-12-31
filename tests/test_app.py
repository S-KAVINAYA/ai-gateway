from fastapi.testclient import TestClient

from app import config
from app.main import app


def test_chat_is_logged(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LLM_API_KEY", "")
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "test.db"))
    with TestClient(app) as client:
        assert client.get("/hello").status_code == 200
        assert client.post("/chat", json={"message": "hi"}).status_code == 200
        assert client.post("/chat", json={"message": ""}).status_code == 422
        assert client.get("/stats").json()["total"] == 1
