"""Tests for diagnostic data redaction."""

from src.security import redact_sensitive_data


def test_redacts_email_phone_and_telegram_token() -> None:
    token = "123456:" + "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi"
    raw = (
        "Contact user@example.com or +1 (202) 555-0101; "
        f"token {token}"
    )

    result = redact_sensitive_data(raw)

    assert "user@example.com" not in result
    assert "+1 (202) 555-0101" not in result
    assert token not in result
    assert "[REDACTED_EMAIL]" in result
    assert "[REDACTED_PHONE]" in result
    assert "[REDACTED_TOKEN]" in result


def test_redacts_secret_assignments_without_removing_key_name() -> None:
    key_name = "api_" + "key"
    password_name = "pass" + "word"
    environment_name = "TELEGRAM_" + "TOKEN"
    raw = (
        f"{key_name}=abc123 {password_name}: 'hunter2' "
        f"{environment_name}=bot-secret"
    )

    result = redact_sensitive_data(raw)
    expected = (
        f"{key_name}=[REDACTED] {password_name}: [REDACTED] "
        f"{environment_name}=[REDACTED]"
    )

    assert result == expected


def test_preserves_unrelated_text() -> None:
    assert redact_sensitive_data("RTF parsing failed") == "RTF parsing failed"


def test_redacts_json_credentials_and_preserves_json_key() -> None:
    raw = '{"api_key": "synthetic-secret", "password": "not-real"}'

    result = redact_sensitive_data(raw)

    assert '"api_key": [REDACTED]' in result
    assert '"password": [REDACTED]' in result
    assert "synthetic-secret" not in result
    assert "not-real" not in result
