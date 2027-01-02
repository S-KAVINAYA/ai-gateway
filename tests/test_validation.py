import pytest

from conftest import ask


@pytest.mark.parametrize("message", ["", " ", "   \n\t  ", "a" * 4001])
def test_invalid_messages_are_rejected(client, model, message):
    assert ask(client, message).status_code == 422
    assert model.calls == []


@pytest.mark.parametrize("message", ["a", "a" * 4000, "  def f():\n      pass\n"])
def test_valid_messages_are_kept_exactly(client, model, message):
    assert ask(client, message).status_code == 200
    assert model.calls[0][1] == message
