import pytest

from app import config


@pytest.fixture(autouse=True)
def no_password(monkeypatch):
    monkeypatch.setattr(config, "APP_PASSWORD", "")
