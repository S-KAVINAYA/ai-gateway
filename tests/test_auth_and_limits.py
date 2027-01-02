import sqlite3
from contextlib import closing

import pytest

from app import clients, config, limiter
from conftest import KEY_A, KEY_B, ask


@pytest.mark.parametrize("key", ["", "wrong-key-wrong-key-00", KEY_A[:-1], KEY_A + "x"])
def test_bad_keys_are_refused_without_calling_the_model(client, model, key):
    response = ask(client, key=key)
    assert response.status_code == 401 and model.calls == []


def test_missing_header_and_password_are_not_api_credentials(client, model, monkeypatch):
    monkeypatch.setattr(config, "APP_PASSWORD", "dash-password")
    response = client.post("/chat", json={"message": "hi"}, auth=("a", "dash-password"))
    assert response.status_code == 401
    assert ask(client).status_code == 200  # a key alone is enough
    assert client.get("/stats", headers={"x-api-key": KEY_A}).status_code == 401  # a key is not the password
    assert client.get("/stats", auth=("a", "dash-password")).status_code == 200


def test_no_configured_clients_means_closed(client, model, monkeypatch):
    monkeypatch.setattr(config, "CLIENT_API_KEYS", "")
    assert ask(client).status_code == 503


def test_changing_headers_does_not_bypass_the_limit(client, model, monkeypatch):
    monkeypatch.setattr(config, "RATE_LIMIT_PER_MINUTE", 2)
    codes = [ask(client, f"q{i}", **{"x-user-id": f"u{i}", "x-forwarded-for": f"10.0.0.{i}"}).status_code for i in range(4)]
    assert codes == [200, 200, 429, 429]
    assert ask(client, key=KEY_B).status_code == 200  # other clients are unaffected


def test_global_limit(client, model, monkeypatch):
    monkeypatch.setattr(config, "GLOBAL_RATE_LIMIT_PER_MINUTE", 1)
    assert ask(client).status_code == 200
    blocked = ask(client, key=KEY_B)
    assert blocked.status_code == 429 and int(blocked.headers["retry-after"]) >= 1
    assert len(limiter._clients["bob"]) == 0  # the refused request was not counted


def test_window_expires_and_zero_limit_blocks(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(limiter.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(config, "RATE_LIMIT_PER_MINUTE", 1)
    assert limiter.check("alice") == 0 and limiter.check("alice") == 60
    now[0] += 60
    assert limiter.check("alice") == 0
    monkeypatch.setattr(config, "RATE_LIMIT_PER_MINUTE", 0)
    assert limiter.check("bob") == 60


def test_keys_never_appear_in_responses_logs_or_database(client, model, caplog):
    secret = "leak-check-secret-key-123456"
    refused = ask(client, key=secret)
    invalid = ask(client, "   ")
    ask(client)
    with closing(sqlite3.connect(config.DB_PATH)) as conn:
        dump = "".join(conn.iterdump())
    text = refused.text + invalid.text + client.get("/dashboard").text + dump + caplog.text
    assert secret not in text and KEY_A not in text


@pytest.mark.parametrize("bad", ["alice", "alice:short", ":" + "k" * 20, f"a:{KEY_A},a:{KEY_B}", f"a:{KEY_A},b:{KEY_A}"])
def test_bad_key_settings_are_rejected(bad):
    with pytest.raises(ValueError) as error:
        clients.parse(bad)
    assert KEY_A not in str(error.value)


def test_password_checks(client, monkeypatch):
    monkeypatch.setattr(config, "APP_PASSWORD", "secret")
    assert client.get("/hello").status_code == 200
    assert client.get("/docs").status_code == 401
    assert client.get("/stats", auth=("a", "wrong")).status_code == 401
    for header in ("Bearer x", "Basic !!!not-base64"):
        assert client.get("/stats", headers={"authorization": header}).status_code == 401


def test_public_server_without_password_is_closed(client, monkeypatch):
    monkeypatch.setattr(config, "ON_RENDER", True)
    assert client.get("/").status_code == 503
