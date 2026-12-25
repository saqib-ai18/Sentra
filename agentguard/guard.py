
from agentguard.detector import detect_sensitive_data
from agentguard.memory import SessionMemory
from agentguard.policy import apply_policy


MAX_MESSAGE_BYTES = 1_000_000


def process_message(text, memory, direction):
    if not isinstance(text, str):
        raise TypeError("text must be a string")

    if len(text.encode("utf-8")) > MAX_MESSAGE_BYTES:
        raise ValueError("Message exceeds maximum size")

    if not isinstance(memory, SessionMemory):
        raise TypeError("memory must be a SessionMemory instance")

    if direction == "incoming":
        findings = detect_sensitive_data(text)

        for values in findings.values():
            for secret in values:
                memory.remember(secret)

        return {
            "allowed": True,
            "message": text
        }

    elif direction == "outgoing":
        if memory.contains(text):
            return {
                "allowed": False,
                "message": text
            }

        return apply_policy(text, "block")

    else:
        raise ValueError("Unsupported message direction")
