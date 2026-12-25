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

def test_contains_rejects_non_string_input():
    memory = SessionMemory()

    with pytest.raises(TypeError, match="text must be a string"):
        memory.contains(None)

def test_clear_removes_all_secrets():
    memory = SessionMemory()

    memory.remember("sk-secret12345678")
    memory.remember("user@example.com")

    memory.clear()

    assert not memory.contains("sk-secret12345678")
    assert not memory.contains("user@example.com")

def test_default_memory_limit():
    memory = SessionMemory()

    assert memory.max_secrets == 1000

def test_custom_memory_limit():
    memory = SessionMemory(max_secrets=2)

    assert memory.max_secrets == 2

def test_memory_limit_prevents_new_secrets():
    memory = SessionMemory(max_secrets=2)

    memory.remember("secret_one")
    memory.remember("secret_two")

    with pytest.raises(RuntimeError, match="Session memory limit reached"):
        memory.remember("secret_three")

    assert memory.contains("secret_one")
    assert memory.contains("secret_two")

def test_duplicate_secret_does_not_exceed_memory_limit():
    memory = SessionMemory(max_secrets=1)

    memory.remember("secret_one")
    memory.remember("secret_one")

    assert len(memory.secrets) == 1

@pytest.mark.parametrize("value", [0, -1])
def test_rejects_non_positive_memory_limit(value):
    with pytest.raises(ValueError, match="max_secrets must be positive"):
        SessionMemory(max_secrets=value)


@pytest.mark.parametrize("value", [None, 2.5, True])
def test_rejects_invalid_memory_limit_type(value):
    with pytest.raises(TypeError, match="max_secrets must be an integer"):
        SessionMemory(max_secrets=value)

def test_default_memory_byte_limit():
    memory = SessionMemory()

    assert memory.max_bytes == 1_000_000
    assert memory.total_bytes == 0


def test_tracks_secret_bytes():
    memory = SessionMemory()

    memory.remember("secret")

    assert memory.total_bytes == len("secret".encode("utf-8"))


def test_memory_byte_limit_prevents_new_secrets():
    memory = SessionMemory(max_bytes=5)

    memory.remember("12345")

    with pytest.raises(RuntimeError, match="Session memory limit reached"):
        memory.remember("6")

    assert memory.contains("12345")
    assert memory.total_bytes == 5


def test_duplicate_secret_does_not_increase_byte_usage():
    memory = SessionMemory(max_bytes=5)

    memory.remember("12345")
    memory.remember("12345")

    assert memory.total_bytes == 5


def test_clear_resets_byte_usage():
    memory = SessionMemory()

    memory.remember("secret")
    memory.clear()

    assert memory.total_bytes == 0
    assert len(memory.secrets) == 0


def test_tracks_utf8_byte_size():
    memory = SessionMemory()

    memory.remember("café")

    assert memory.total_bytes == len("café".encode("utf-8"))

@pytest.mark.parametrize("value", [0, -1])
def test_rejects_non_positive_byte_limit(value):
    with pytest.raises(ValueError, match="max_bytes must be positive"):
        SessionMemory(max_bytes=value)


@pytest.mark.parametrize("value", [None, 2.5, True])
def test_rejects_invalid_byte_limit_type(value):
    with pytest.raises(TypeError, match="max_bytes must be an integer"):
        SessionMemory(max_bytes=value)


def test_rejects_empty_secret():
    memory = SessionMemory()

    with pytest.raises(ValueError, match="secret must not be empty"):
        memory.remember("")


def test_default_session_ttl():
    memory = SessionMemory()

    assert memory.ttl_seconds == 3600


def test_custom_session_ttl():
    memory = SessionMemory(ttl_seconds=1800)

    assert memory.ttl_seconds == 1800


def test_expired_session_clears_secrets(monkeypatch):
    current_time = [100.0]

    monkeypatch.setattr(
        "agentguard.memory.time.monotonic",
        lambda: current_time[0]
    )

    memory = SessionMemory(ttl_seconds=10)
    memory.remember("sk-secret12345678")

    current_time[0] += 10

    assert not memory.contains("sk-secret12345678")
    assert memory.total_bytes == 0
    assert len(memory.secrets) == 0

def test_expired_session_rejects_new_secrets(monkeypatch):
    current_time = [100.0]

    monkeypatch.setattr(
        "agentguard.memory.time.monotonic",
        lambda: current_time[0]
    )

    memory = SessionMemory(ttl_seconds=10)
    memory.remember("secret_one")

    current_time[0] += 10

    with pytest.raises(RuntimeError, match="Session has expired"):
        memory.remember("secret_two")

    assert len(memory.secrets) == 0


def test_clear_restarts_session_lifetime(monkeypatch):
    current_time = [100.0]

    monkeypatch.setattr(
        "agentguard.memory.time.monotonic",
        lambda: current_time[0]
    )

    memory = SessionMemory(ttl_seconds=10)
    memory.remember("secret_one")

    current_time[0] += 9
    memory.clear()

    memory.remember("secret_two")

    current_time[0] += 9

    assert memory.contains("secret_two")
