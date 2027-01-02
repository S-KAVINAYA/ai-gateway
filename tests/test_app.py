import sqlite3
from contextlib import closing

import httpx

from app import config, database
from conftest import ask


def test_chat_is_logged_with_server_side_identity(client, model):
    assert ask(client, **{"x-user-id": "someone-else"}).status_code == 200
    with closing(sqlite3.connect(config.DB_PATH)) as conn:
        row = conn.execute("SELECT user_id, success FROM requests").fetchone()
    assert row == ("alice", 1)


def test_backup_model_is_used_when_main_times_out(client, monkeypatch):
    from app import llm

    async def fake(name, message):
        if name == "main":
            raise httpx.ReadTimeout("slow")
        return "ok", 5

    monkeypatch.setattr(llm, "_call", fake)
    body = ask(client).json()
    assert (body["model"], body["attempts"]) == ("backup", 2)


def test_both_models_failing_is_logged_as_failure(client, model):
    model.error = httpx.ConnectError("down")
    assert ask(client).status_code == 502
    stats = client.get("/stats").json()
    assert (stats["total"], stats["failed"]) == (1, 1)
    model.error = None
    assert ask(client).json()["cached"] is False  # the failure was not cached


def test_old_database_is_upgraded():
    conn = sqlite3.connect(config.DB_PATH)
    conn.execute("CREATE TABLE requests (id INTEGER PRIMARY KEY, created_at TEXT, model TEXT, latency_ms INTEGER, total_tokens INTEGER, success INTEGER, error TEXT)")
    conn.close()
    database.init_db()
    database.log_request("m", 1, 1, True, user_id="u", coalesced=True)
    assert database.get_stats()["shared_calls"] == 1


def test_database_failure_does_not_lose_the_answer(client, model, monkeypatch):
    from app import cache

    def broken(*args, **kwargs):
        raise sqlite3.OperationalError("disk I/O error")

    for module, name in ((cache, "get"), (cache, "put"), (database, "log_request")):
        monkeypatch.setattr(module, name, broken)
    assert ask(client).json()["reply"] == "answer 1"


def test_dashboard_page_and_data(client, model):
    assert "AI Gateway" in client.get("/").text
    ask(client)
    data = client.get("/dashboard").json()
    assert data["models"] == [{"model": "main", "count": 1}]
    assert len(data["recent"]) == 1


def test_mock_mode_without_provider_key(client, monkeypatch):
    monkeypatch.setattr(config, "LLM_API_KEY", "")
    assert ask(client).json()["model"] == "mock"
