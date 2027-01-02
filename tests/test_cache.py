import sqlite3
from contextlib import closing

import pytest

from app import cache, config, llm
from conftest import KEY_B, ask


@pytest.mark.parametrize("first, second", [
    ("if x:\n    a()\nb()", "if x:\n    a()\n    b()"),  # indentation
    ("a b", "a\nb"),                                       # line break
    ("a b", "a  b"),                                       # spacing
    ("hi", "hi "),                                         # trailing space
])
def test_whitespace_differences_are_different_questions(client, model, first, second):
    ask(client, first)
    assert ask(client, second).json()["cached"] is False
    assert model.calls[-1][1] == second  # sent to the model unchanged
    assert ask(client, first).json()["cached"] is True


@pytest.mark.parametrize("setting, value", [
    ("LLM_BASE_URL", "http://other.test/v1/"), ("LLM_MODEL", "main-2"), ("LLM_BACKUP_MODEL", "backup-2"),
    ("LLM_REASONING_EFFORT", "high"), ("SYSTEM_PROMPT", "new prompt"),
])
def test_configuration_change_invalidates_cache(client, model, monkeypatch, setting, value):
    ask(client)
    monkeypatch.setattr(llm if setting == "SYSTEM_PROMPT" else config, setting, value)
    assert ask(client).json()["cached"] is False


def test_one_client_never_gets_anothers_cached_answer(client, model):
    first = ask(client).json()
    other = ask(client, key=KEY_B).json()
    assert other["cached"] is False and other["reply"] != first["reply"]
    assert ask(client, key=KEY_B).json()["reply"] == other["reply"]


def test_fields_cannot_spill_into_each_other(monkeypatch):
    monkeypatch.setattr(llm, "SYSTEM_PROMPT", "p|q")
    one = cache.make_key("alice", "r")
    monkeypatch.setattr(llm, "SYSTEM_PROMPT", "p")
    assert cache.make_key("alice", "q|r") != one


def test_expired_entries_are_ignored_and_deleted(client, model, monkeypatch):
    now = [1_000_000.0]
    monkeypatch.setattr(cache.time, "time", lambda: now[0])
    ask(client, "old")
    now[0] += config.CACHE_TTL_SECONDS + 1
    assert ask(client, "old").json()["cached"] is False
    now[0] += config.CACHE_TTL_SECONDS + 1
    ask(client, "new")  # writing removes everything expired
    with closing(sqlite3.connect(config.DB_PATH)) as conn:
        assert conn.execute("SELECT COUNT(*) FROM cache").fetchone()[0] == 1
