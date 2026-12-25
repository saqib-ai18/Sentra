from agentguard.detector import detect_sensitive_data


def apply_policy(text, action):
    findings = detect_sensitive_data(text)
    has_sensitive_data = any(findings.values())

    if action == "allow":
        return {
            "allowed": True,
            "message": text
        }

    elif action == "block":
        return {
            "allowed": not has_sensitive_data,
            "message": text
        }

    elif action == "redact":
        redacted_text = text

        for values in findings.values():
            for value in values:
                redacted_text = redacted_text.replace(
                    value, "[REDACTED]"
                )

        return {
            "allowed": True,
            "message": redacted_text
        }

    else:
        raise ValueError("Unsupported policy action")