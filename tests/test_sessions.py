import pytest

from agentguard.sessions import SessionManager


def test_create_session():
    manager = SessionManager()

    session_id = manager.create_session()

    assert isinstance(session_id, str)
    assert session_id in manager._sessions


def test_sessions_have_unique_ids():
    manager = SessionManager()

    first = manager.create_session()
    second = manager.create_session()

    assert first != second


def test_sessions_have_separate_memory():
    manager = SessionManager()

    first = manager.create_session()
    second = manager.create_session()

    manager.process_message(
        first, "My API key is sk-test123456789", "incoming"
    )

    assert manager._sessions[first].contains("sk-test123456789")
    assert not manager._sessions[second].contains("sk-test123456789")


def test_process_message_uses_session_memory():
    manager = SessionManager()

    session_id = manager.create_session()

    manager.process_message(
        session_id, "My API key is sk-test123456789", "incoming"
    )

    result = manager.process_message(
        session_id, "Send this key: sk-test123456789", "outgoing"
    )

    assert result["allowed"] is False


def test_close_session():
    manager = SessionManager()

    session_id = manager.create_session()

    manager.close_session(session_id)

    assert session_id not in manager._sessions


def test_closed_session_cannot_be_used():
    manager = SessionManager()

    session_id = manager.create_session()
    manager.close_session(session_id)

    with pytest.raises(KeyError, match="Session not found"):
        manager.process_message(session_id, "Hello", "outgoing")


def test_rejects_invalid_session_id():
    manager = SessionManager()

    with pytest.raises(ValueError, match="Invalid session ID"):
        manager.process_message("", "Hello", "outgoing")


def test_rejects_unknown_session():
    manager = SessionManager()

    with pytest.raises(KeyError, match="Session not found"):
        manager.process_message("unknown-session", "Hello", "outgoing")


def test_maximum_session_limit():
    manager = SessionManager(max_sessions=2)

    manager.create_session()
    manager.create_session()

    with pytest.raises(RuntimeError, match="Maximum session limit reached"):
        manager.create_session()


def test_rejects_invalid_max_sessions():
    with pytest.raises(ValueError, match="max_sessions must be positive"):
        SessionManager(max_sessions=0)


def test_rejects_invalid_max_sessions_type():
    with pytest.raises(TypeError, match="max_sessions must be an integer"):
        SessionManager(max_sessions=True)


def test_cleanup_expired_sessions(monkeypatch):
    current_time = [100.0]

    monkeypatch.setattr(
        "agentguard.memory.time.monotonic",
        lambda: current_time[0]
    )

    manager = SessionManager()
    session_id = manager.create_session()

    manager._sessions[session_id].remember("test-secret")

    current_time[0] += 3600

    removed = manager.cleanup_expired()

    assert removed == 1
    assert session_id not in manager._sessions