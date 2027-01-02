"""Regression tests for the second audit."""
import sqlite3
from contextlib import closing

import httpx
import pytest

from app import config, database, limiter, llm
from conftest import KEY_A, ask


@pytest.mark.parametrize("setting, value", [("LLM_TIMEOUT", 1.0), ("LLM_RETRIES", 3), ("REQUEST_DEADLINE", 2.0)])
def test_fallback_settings_invalidate_cache(client, model, setting, value, monkeypatch):
    ask(client)
    assert ask(client).json()["cached"] is True
    monkeypatch.setattr(config, setting, value)
    assert ask(client).json()["cached"] is False


def bad(client, **headers):
    return client.post("/chat", json={"message": "hi"}, headers={"x-api-key": "wrong", **headers})


def test_invalid_keys_are_limited_and_headers_do_not_help(client, model, monkeypatch):
    monkeypatch.setattr(config, "AUTH_FAIL_LIMIT_PER_IP", 3)
    codes = [bad(client, **{"x-forwarded-for": f"9.9.9.{i}"}).status_code for i in range(5)]
    assert codes == [401, 401, 401, 429, 429]
    assert int(bad(client).headers["retry-after"]) >= 1
    assert model.calls == []


def test_flood_does_not_lock_out_or_use_the_quota_of_valid_clients(client, model, monkeypatch):
    monkeypatch.setattr(config, "AUTH_FAIL_LIMIT_PER_IP", 2)
    monkeypatch.setattr(config, "RATE_LIMIT_PER_MINUTE", 2)
    monkeypatch.setattr(config, "GLOBAL_RATE_LIMIT_PER_MINUTE", 2)
    for _ in range(20):
        bad(client)
    assert [ask(client, f"q{i}").status_code for i in range(3)] == [200, 200, 429]


def test_invalid_key_is_refused_before_the_body_is_parsed(client):
    response = client.post("/chat", content=b"{not json", headers={"content-type": "application/json", "x-api-key": "wrong"})
    assert response.status_code == 401


def test_global_failure_limit_bounds_memory_and_expires(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(limiter.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(config, "AUTH_FAIL_LIMIT_GLOBAL", 5)
    waits = [limiter.auth_failure(f"10.0.0.{i}") for i in range(50)]
    assert waits[:5] == [0] * 5 and all(waits[5:]) and len(limiter._failures) == 5
    now[0] += 60
    assert limiter.auth_failure("10.0.0.99") == 0


def test_attempts_include_retries_and_backup(client, monkeypatch):
    monkeypatch.setattr(config, "LLM_RETRIES", 1)
    seen = []

    async def fake(name, message):
        seen.append(name)
        if name == "main":
            raise httpx.ConnectError("down")
        return "ok", 5

    async def no_wait(seconds):
        pass

    monkeypatch.setattr(llm, "_call", fake)
    monkeypatch.setattr(llm.asyncio, "sleep", no_wait)
    assert ask(client).json()["model"] == "backup"
    ask(client)  # cached: no new provider call
    stats, data = client.get("/stats").json(), client.get("/dashboard").json()
    assert (stats["upstream_attempts"], stats["failed_attempts"]) == (3, 2)
    assert data["models"] == [{"model": "backup", "count": 1}]
    assert [(u["model"], u["attempts"], u["failed"]) for u in data["upstream"]] == [("main", 2, 2), ("backup", 1, 0)]


def test_failed_requests_record_their_attempts(client, model):
    model.error = httpx.ReadTimeout("slow")
    assert ask(client).status_code == 502
    stats = client.get("/stats").json()
    assert (stats["upstream_attempts"], stats["failed_attempts"], stats["avg_provider_latency_ms"]) == (2, 2, 0)


def test_provider_time_and_request_time_are_separate():
    database.init_db()
    database.log_attempts([("main", 100, "HTTP 503"), ("main", 300, "ok"), ("backup", 500, "ok")])
    database.log_request("main", 1000, 5, True)
    database.log_request("main", 2000, 0, True, coalesced=True)
    database.log_request("main", 10, 0, True, cached=True)
    database.log_request("mock", 0, 0, True)
    stats = database.get_stats()
    assert stats["avg_provider_latency_ms"] == 400
    assert stats["avg_uncached_latency_ms"] == 1500
    assert stats["avg_cache_latency_ms"] == 10


def test_migration_keeps_history(client):
    with closing(sqlite3.connect(config.DB_PATH)) as conn, conn:
        conn.execute("DROP TABLE attempts")
    database.log_request("main", 7, 3, True)
    database.init_db()
    database.init_db()  # safe to run twice
    stats = database.get_stats()
    assert (stats["total"], stats["total_tokens"], stats["upstream_attempts"]) == (1, 3, 0)
