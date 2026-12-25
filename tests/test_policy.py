from agentguard.policy import apply_policy


def test_allow_message():
    message = "Hello, how are you?"

    result = apply_policy(message, "allow")

    assert result["allowed"] is True
    assert result["message"] == message


def test_block_sensitive_data():
    message = "My API key is sk-test123456789"

    result = apply_policy(message, "block")

    assert result["allowed"] is False


def test_redact_sensitive_data():
    message = "My API key is sk-test123456789"

    result = apply_policy(message, "redact")

    assert result["allowed"] is True
    assert result["message"] == "My API key is [REDACTED]"

