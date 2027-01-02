"""These run the real _call and ask_model against a fake network."""
import asyncio

import httpx
import pytest

from app import config, llm
from conftest import ask

GOOD = {"choices": [{"message": {"content": "hello"}}], "usage": {"total_tokens": 7}}
BAD = {
    "not json": httpx.Response(200, text="<html>oops</html>"),
    "no choices": httpx.Response(200, json={}),
    "empty choices": httpx.Response(200, json={"choices": []}),
    "wrong type": httpx.Response(200, json=["x"]),
    "missing content": httpx.Response(200, json={"choices": [{"message": {}}]}),
    "null content": httpx.Response(200, json={"choices": [{"message": {"content": None}}]}),
    "empty content": httpx.Response(200, json={"choices": [{"message": {"content": ""}}]}),
    "blank content": httpx.Response(200, json={"choices": [{"message": {"content": " \n "}}]}),
}


def fake_network(monkeypatch, handler):
    seen = []

    async def record(request):
        model = "backup" if b'"backup"' in request.content else "main"
        seen.append(model)
        result = handler(model, len(seen))
        if asyncio.iscoroutine(result):
            result = await result
        if isinstance(result, Exception):
            raise result
        return result

    async def no_wait(seconds):
        pass

    monkeypatch.setattr(llm, "_transport", httpx.MockTransport(record))
    monkeypatch.setattr(llm, "_client", None)
    monkeypatch.setattr(llm.asyncio, "sleep", no_wait)
    return seen


@pytest.mark.parametrize("bad", BAD)
def test_invalid_response_goes_to_backup(client, monkeypatch, bad):
    monkeypatch.setattr(config, "LLM_RETRIES", 1)
    seen = fake_network(monkeypatch, lambda model, n: BAD[bad] if model == "main" else httpx.Response(200, json=GOOD))
    body = ask(client).json()
    assert (body["model"], body["reply"], seen) == ("backup", "hello", ["main", "backup"])


@pytest.mark.parametrize("bad", BAD)
def test_invalid_response_from_both_is_a_failure(client, monkeypatch, bad):
    fake_network(monkeypatch, lambda model, n: BAD[bad])
    assert ask(client).status_code == 502
    assert client.get("/stats").json()["failed"] == 1


@pytest.mark.parametrize("failure, expected", [
    *[(code, ["main", "main", "backup", "backup"]) for code in (429, 500, 502, 503, 504)],
    (httpx.ConnectError("x"), ["main", "main", "backup", "backup"]),
    (httpx.DecodingError("x"), ["main", "main", "backup", "backup"]),
    (404, ["main", "backup"]),
    (400, ["main"]), (401, ["main"]), (403, ["main"]),
])
def test_retry_rules(monkeypatch, failure, expected):
    monkeypatch.setattr(config, "LLM_RETRIES", 1)
    monkeypatch.setattr(config, "REQUEST_DEADLINE", 100.0)
    seen = fake_network(monkeypatch, lambda model, n: httpx.Response(failure) if isinstance(failure, int) else failure)
    with pytest.raises(llm.LLMError):
        asyncio.run(llm.ask_model("q"))
    assert seen == expected


def test_retry_can_succeed_and_client_is_reused(monkeypatch):
    monkeypatch.setattr(config, "LLM_RETRIES", 1)
    fake_network(monkeypatch, lambda model, n: httpx.Response(503) if n == 1 else httpx.Response(200, json=GOOD))

    async def run():
        first = await llm.ask_model("q")
        used = llm._client
        await llm.ask_model("q")
        same = used is llm._client
        await llm.close_client()
        return first, same

    assert asyncio.run(run()) == (("hello", 7, "main", 2), True)


def test_hanging_main_model_leaves_time_for_backup(monkeypatch):
    monkeypatch.setattr(config, "REQUEST_DEADLINE", 0.4)

    async def hang():
        await asyncio.Event().wait()

    fake_network(monkeypatch, lambda model, n: hang() if model == "main" else httpx.Response(200, json=GOOD))
    assert asyncio.run(llm.ask_model("q"))[2] == "backup"


def test_overall_deadline(monkeypatch):
    monkeypatch.setattr(config, "REQUEST_DEADLINE", 0.2)
    monkeypatch.setattr(config, "LLM_RETRIES", 5)

    async def hang():
        await asyncio.Event().wait()

    fake_network(monkeypatch, lambda model, n: hang())

    async def run():
        started = asyncio.get_running_loop().time()
        with pytest.raises(llm.LLMError):
            await llm.ask_model("q")
        return asyncio.get_running_loop().time() - started

    assert asyncio.run(run()) < 1
