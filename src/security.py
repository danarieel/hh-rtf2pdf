"""Redact credentials and common personal identifiers from diagnostics."""

from __future__ import annotations

import re

EMAIL_RE = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w.-]+\.[A-Za-zА-Яа-я]{2,}")
TELEGRAM_TOKEN_RE = re.compile(r"\b\d{6,}:[A-Za-z0-9_-]{20,}\b")
SECRET_ASSIGNMENT_RE = re.compile(
    r"""(?i)(["']?[\w-]*(?:api[_-]?key|token|secret|password)["']?)"""
    r"""(\s*[:=]\s*)(?:"[^"]*"|'[^']*'|[^\s,;}\]]+)"""
)
PHONE_RE = re.compile(r"(?<!\w)(\+?\d[\d\s().-]{7,}\d)(?!\w)")


def _redact_phone(match: re.Match[str]) -> str:
    digits = re.sub(r"\D", "", match.group(1))
    return "[REDACTED_PHONE]" if 10 <= len(digits) <= 15 else match.group(1)


def redact_sensitive_data(value: str) -> str:
    """Mask credentials, email addresses, and phone numbers in diagnostic text."""
    redacted = TELEGRAM_TOKEN_RE.sub("[REDACTED_TOKEN]", value)
    redacted = SECRET_ASSIGNMENT_RE.sub(
        lambda match: f"{match.group(1)}{match.group(2)}[REDACTED]",
        redacted,
    )
    redacted = EMAIL_RE.sub("[REDACTED_EMAIL]", redacted)
    return PHONE_RE.sub(_redact_phone, redacted)
