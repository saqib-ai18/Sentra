from agentguard.detector import detect_sensitive_data
from agentguard.memory import SessionMemory
from agentguard.policy import apply_policy


def process_message(text, memory, direction):
    if not isinstance(text, str):
        raise TypeError("text must be a string")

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
