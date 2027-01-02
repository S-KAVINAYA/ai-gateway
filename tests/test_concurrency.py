import asyncio

import httpx
import pytest

from app import cache, database, llm, service
from app.main import app
from conftest import KEY_A, KEY_B


@pytest.fixture
def slow_model(monkeypatch):
    calls = []

    async def fake(name, message):
        calls.append(message)
        await asyncio.sleep(0.2)
        if message == "fail":
            raise httpx.ConnectError("down")
        return "ok", 5

    monkeypatch.setattr(llm, "_call", fake)
    database.init_db()
    cache.init_cache()
    return calls


def send(requests):
    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            return await asyncio.gather(*(
                client.post("/chat", json={"message": m}, headers={"x-api-key": k}) for m, k in requests))

    return asyncio.run(run())


def test_identical_requests_share_one_model_call(slow_model):
    responses = send([("same", KEY_A)] * 10)
    assert len(slow_model) == 1 and {r.json()["reply"] for r in responses} == {"ok"}
    stats = database.get_stats()
    assert (stats["total"], stats["total_tokens"], stats["tokens_saved"]) == (10, 5, 45)
    assert stats["shared_calls"] + stats["cache_hits"] == 9
    assert service._inflight == {}


def test_different_clients_or_messages_are_not_shared(slow_model):
    send([("same", KEY_A), ("same", KEY_B), ("other", KEY_A)])
    assert len(slow_model) == 3


def test_shared_failure_reaches_everyone_and_is_not_remembered(slow_model, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "LLM_BACKUP_MODEL", "")
    assert [r.status_code for r in send([("fail", KEY_A)] * 3)] == [502] * 3
    assert len(slow_model) == 1 and database.get_stats()["failed"] == 3
    send([("fail", KEY_A)])
    assert len(slow_model) == 2


def test_one_caller_leaving_does_not_cancel_the_others(slow_model):
    async def run():
        first = asyncio.create_task(service.answer("alice", "x"))
        second = asyncio.create_task(service.answer("alice", "x"))
        await asyncio.sleep(0.05)
        first.cancel()
        return await second

    result, shared = asyncio.run(run())
    assert result["reply"] == "ok" and shared
