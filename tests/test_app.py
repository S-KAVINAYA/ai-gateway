import httpx
from fastapi.testclient import TestClient

from app import config, llm
from app.main import app


def test_chat_is_logged(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LLM_API_KEY", "")
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "test.db"))
    with TestClient(app) as client:
        assert client.get("/hello").status_code == 200
        assert client.post("/chat", json={"message": "hi"}).status_code == 200
        assert client.post("/chat", json={"message": ""}).status_code == 422
        assert client.get("/stats").json()["total"] == 1


def test_backup_model_is_used_when_main_fails(tmp_path, monkeypatch):
    async def fake_call(model, message):
        if model == "main-model":
            raise httpx.ReadTimeout("slow")
        return "ok", 5

    monkeypatch.setattr(config, "LLM_API_KEY", "test-key")
    monkeypatch.setattr(config, "LLM_MODEL", "main-model")
    monkeypatch.setattr(config, "LLM_BACKUP_MODEL", "backup-model")
    monkeypatch.setattr(config, "LLM_RETRIES", 0)
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setattr(llm, "_call", fake_call)
    with TestClient(app) as client:
        body = client.post("/chat", json={"message": "hi"}).json()
    assert body["model"] == "backup-model"
    assert body["attempts"] == 2
