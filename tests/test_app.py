import sqlite3

import httpx
from fastapi.testclient import TestClient

from app import config, database, limiter, llm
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


def test_repeated_question_is_cached_and_users_are_limited(tmp_path, monkeypatch):
    calls = []

    async def fake_call(model, message):
        calls.append(message)
        return "ok", 5

    monkeypatch.setattr(config, "LLM_API_KEY", "test-key")
    monkeypatch.setattr(config, "RATE_LIMIT_PER_MINUTE", 2)
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setattr(llm, "_call", fake_call)
    limiter.reset()
    with TestClient(app) as client:
        first = client.post("/chat", json={"message": "hi"}).json()
        second = client.post("/chat", json={"message": "hi"}).json()
        third = client.post("/chat", json={"message": "hi"})
        other = client.post("/chat", json={"message": "hi"}, headers={"x-user-id": "friend"})
        stats = client.get("/stats").json()
    assert (first["cached"], second["cached"], len(calls)) == (False, True, 1)
    assert third.status_code == 429
    assert other.status_code == 200
    assert stats["tokens_saved"] == 10


def test_old_database_is_upgraded(tmp_path, monkeypatch):
    path = str(tmp_path / "old.db")
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE requests (id INTEGER PRIMARY KEY, created_at TEXT, model TEXT, latency_ms INTEGER, total_tokens INTEGER, success INTEGER, error TEXT)")
    conn.close()
    monkeypatch.setattr(config, "DB_PATH", path)
    database.init_db()
    database.log_request("m", 1, 1, True, user_id="u")
    assert database.get_stats()["total"] == 1


def test_dashboard_page_and_data(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LLM_API_KEY", "")
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "test.db"))
    limiter.reset()
    with TestClient(app) as client:
        assert "AI Gateway" in client.get("/").text
        client.post("/chat", json={"message": "hi"})
        data = client.get("/dashboard").json()
    assert data["models"] == [{"model": "mock", "count": 1}]
    assert len(data["recent"]) == 1


def test_password_protects_everything_but_hello(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "APP_PASSWORD", "secret")
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "test.db"))
    with TestClient(app) as client:
        assert client.get("/hello").status_code == 200
        assert client.get("/stats").status_code == 401
        assert client.get("/stats", auth=("a", "wrong")).status_code == 401
        assert client.get("/stats", auth=("a", "secret")).status_code == 200


def test_public_server_without_password_is_closed(monkeypatch):
    monkeypatch.setattr(config, "APP_PASSWORD", "")
    monkeypatch.setattr(config, "ON_RENDER", True)
    with TestClient(app) as client:
        assert client.get("/").status_code == 503
