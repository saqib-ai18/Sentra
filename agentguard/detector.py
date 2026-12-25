import re


def detect_api_keys(text):
    pattern = r"(?<![A-Za-z0-9_-])sk-[A-Za-z0-9_-]{8,}(?![A-Za-z0-9_-])"
    matches = re.findall(pattern, text)
    return matches


def detect_emails(text):
    pattern = (
        r"(?<![A-Za-z0-9._%+-])"
        r"[A-Za-z0-9_%+-]+"
        r"(?:\.[A-Za-z0-9_%+-]+)*"
        r"@"
        r"[A-Za-z0-9-]+"
        r"(?:\.[A-Za-z0-9-]+)*"
        r"\.[A-Za-z]{2,}"
        r"(?![A-Za-z0-9._-])"
    )

    matches = re.findall(pattern, text)
    return matches

def detect_phone_numbers(text):
    pattern = r"(?<![A-Za-z0-9_+])(?:\+91[ -]?)?[6-9]\d{4}[ -]?\d{5}(?![A-Za-z0-9_])"
    matches = re.findall(pattern, text)
    return matches

def detect_sensitive_data(text):
    return {
        "api_keys": detect_api_keys(text),
        "emails": detect_emails(text),
        "phone_numbers": detect_phone_numbers(text),
    }