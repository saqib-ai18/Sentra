import pytest
from agentguard.memory import SessionMemory


def test_rejects_non_string_secret():
    memory = SessionMemory()

    with pytest.raises(TypeError, match="secret must be a string"):
        memory.remember(None)


def test_remember_secret():
    memory = SessionMemory()

    memory.remember("sk-test123456789")

    assert memory.contains("sk-test123456789")


def test_detect_previous_secret_in_message():
    memory = SessionMemory()

    memory.remember("sk-test123456789")

    message = "Send this key: sk-test123456789"

    assert memory.contains(message)


def test_unknown_secret():
    memory = SessionMemory()

    assert not memory.contains("sk-unknown123456")
