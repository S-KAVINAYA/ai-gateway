"""Every test starts with its own database and known settings, and never reaches the internet."""
import pytest
from fastapi.testclient import TestClient

from app import config, limiter, llm, service
from app.main import app

KEY_A = "test-key-for-alice-000000"
KEY_B = "test-key-for-bob-11111111"


@pytest.fixture(autouse=True)
def clean_settings(tmp_path, monkeypatch):
    settings = {
        "APP_PASSWORD": "", "ON_RENDER": False, "LLM_API_KEY": "provider-test-key",
        "LLM_BASE_URL": "http://model.test/v1/", "LLM_MODEL": "main", "LLM_BACKUP_MODEL": "backup",
        "LLM_RETRIES": 0, "LLM_TIMEOUT": 5.0, "REQUEST_DEADLINE": 10.0,
        "LLM_REASONING_EFFORT": "low", "DB_PATH": str(tmp_path / "test.db"),
        "CLIENT_API_KEYS": f"alice:{KEY_A},bob:{KEY_B}",
        "RATE_LIMIT_PER_MINUTE": 100, "GLOBAL_RATE_LIMIT_PER_MINUTE": 100, "CACHE_TTL_SECONDS": 3600,
    }
    for name, value in settings.items():
        monkeypatch.setattr(config, name, value)
    limiter.reset()
    service._inflight.clear()


@pytest.fixture
def model(monkeypatch):
    """A fake model. Set model.reply or model.error; model.calls records what was sent."""
    class Fake:
        reply, error, calls = None, None, []

        async def __call__(self, name, message):
            self.calls.append((name, message))
            if self.error:
                raise self.error
            return self.reply or f"answer {len(self.calls)}", 5

    fake = Fake()
    fake.calls = []
    monkeypatch.setattr(llm, "_call", fake)
    return fake


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def ask(client, message="hi", key=KEY_A, **headers):
    return client.post("/chat", json={"message": message}, headers={"x-api-key": key, **headers})
