import re


def detect_api_keys(text):
    pattern = r"(?<![A-Za-z0-9_-])sk-[A-Za-z0-9_-]{8,}(?![A-Za-z0-9_-])"
    matches = re.findall(pattern, text)
    return matches


def detect_emails(text):
    pattern = r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"
    matches = re.findall(pattern, text)
    return matches

def detect_phone_numbers(text):
    pattern = r"\b[6-9]\d{9}\b"
    matches = re.findall(pattern, text)
    return matches

def detect_sensitive_data(text):
    return {
        "api_keys": detect_api_keys(text),
        "emails": detect_emails(text),
        "phone_numbers": detect_phone_numbers(text),
    }