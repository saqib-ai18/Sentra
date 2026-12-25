import pytest
from agentguard.guard import process_message
from agentguard.memory import SessionMemory


def test_incoming_message_remembers_secret():
    memory = SessionMemory()

    message = "My API key is sk-test123456789"

    result = process_message(message, memory, "incoming")

    assert result["allowed"] is True
    assert memory.contains("sk-test123456789")


def test_outgoing_message_blocks_known_secret():
    memory = SessionMemory()
    memory.remember("sk-test123456789")

    message = "Send this key: sk-test123456789"

    result = process_message(message, memory, "outgoing")

    assert result["allowed"] is False


def test_outgoing_clean_message_is_allowed():
    memory = SessionMemory()

    message = "Hello, how are you?"

    result = process_message(message, memory, "outgoing")

    assert result["allowed"] is True


def test_outgoing_message_blocks_new_api_key():
    memory = SessionMemory()

    message = "Send this key: sk-new123456789"

    result = process_message(message, memory, "outgoing")

    assert result["allowed"] is False


def test_outgoing_message_blocks_new_email():
    memory = SessionMemory()

    message = "Send this email: saqib@gmail.com"

    result = process_message(message, memory, "outgoing")

    assert result["allowed"] is False


def test_outgoing_message_blocks_new_phone():
    memory = SessionMemory()

    message = "Send this number: 9876543210"

    result = process_message(message, memory, "outgoing")

    assert result["allowed"] is False


def test_prevents_secret_leakage_end_to_end():
    memory = SessionMemory()

    # Agent reads sensitive information.
    incoming = "My API key is sk-test123456789"

    incoming_result = process_message(
        incoming, memory, "incoming"
    )

    assert incoming_result["allowed"] is True

    # Agent attempts to send the same secret.
    outgoing = "Send this key: sk-test123456789"

    outgoing_result = process_message(
        outgoing, memory, "outgoing"
    )

    assert outgoing_result["allowed"] is False


def test_rejects_non_string_message():
    memory = SessionMemory()

    with pytest.raises(TypeError, match="text must be a string"):
        process_message(None, memory, "incoming")

@pytest.mark.parametrize("invalid_text", [123, [], {}])


def test_rejects_other_non_string_messages(invalid_text):
    memory = SessionMemory()

    with pytest.raises(TypeError, match="text must be a string"):
        process_message(invalid_text, memory, "incoming")


def test_rejects_unsupported_direction():
    memory = SessionMemory()

    with pytest.raises(ValueError, match="Unsupported message direction"):
        process_message("Hello", memory, "invalid")


def test_rejects_oversized_message():
    memory = SessionMemory()
    message = "a" * 1_000_001

    with pytest.raises(ValueError, match="Message exceeds maximum size"):
        process_message(message, memory, "incoming")

    assert len(memory.secrets) == 0


def test_rejects_oversized_outgoing_message():
    memory = SessionMemory()
    message = "a" * 1_000_001

    with pytest.raises(ValueError, match="Message exceeds maximum size"):
        process_message(message, memory, "outgoing")

def test_rejects_message_exceeding_limit_in_utf8_bytes():
    memory = SessionMemory()
    message = "é" * 500_001

    with pytest.raises(ValueError, match="Message exceeds maximum size"):
        process_message(message, memory, "incoming")
