from agentguard.detector import (
    detect_api_keys,
    detect_emails,
    detect_phone_numbers,
    detect_sensitive_data,
)
def test_detect_api_key():
    message = "My API key is sk-test123456789"

    result = detect_api_keys(message)

    assert result == ["sk-test123456789"]

def test_no_api_key():
    message = "Hello, how are you?"

    result = detect_api_keys(message)

    assert result == []

def test_detect_email():
    message = "Contact me at saqib@gmail.com"

    result = detect_emails(message)

    assert result == ["saqib@gmail.com"]

def test_detect_phone():
    message = "My phone number is 9876543210"

    result = detect_phone_numbers(message)

    assert result == ["9876543210"]

def test_detect_sensitive_data():
    message = "Email: saqib@gmail.com, Phone: 9876543210"

    result = detect_sensitive_data(message)

    assert result == {
        "api_keys": [],
        "emails": ["saqib@gmail.com"],
        "phone_numbers": ["9876543210"],
    }

def test_detect_api_key_with_hyphens():
    message = "API key: sk-proj-test123456789"

    assert detect_api_keys(message) == ["sk-proj-test123456789"]


def test_detect_api_key_with_underscores():
    message = "API key: sk-test_123456789"

    assert detect_api_keys(message) == ["sk-test_123456789"]


def test_ignore_api_key_inside_larger_identifier():
    message = "identifier_sk-test123456789"

    assert detect_api_keys(message) == []

def test_detect_email_with_plus():
    message = "Contact: saqib+work@gmail.com"

    assert detect_emails(message) == ["saqib+work@gmail.com"]


def test_ignore_email_with_consecutive_dots():
    message = "Invalid: saqib..work@gmail.com"

    assert detect_emails(message) == []


def test_ignore_email_followed_by_identifier_characters():
    message = "saqib@gmail.com_suffix"

    assert detect_emails(message) == []


def test_detect_phone_with_country_code():
    message = "Call me at +91 9876543210"

    assert detect_phone_numbers(message) == ["+91 9876543210"]


def test_detect_phone_with_spaces():
    message = "My number is 98765 43210"

    assert detect_phone_numbers(message) == ["98765 43210"]


def test_detect_phone_with_hyphen():
    message = "Contact: 98765-43210"

    assert detect_phone_numbers(message) == ["98765-43210"]


def test_ignore_phone_inside_larger_number():
    message = "12398765432109"

    assert detect_phone_numbers(message) == []


def test_ignore_phone_inside_alphanumeric_identifier():
    message = "refA9876543210"

    assert detect_phone_numbers(message) == []
