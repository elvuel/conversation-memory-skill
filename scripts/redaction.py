#!/usr/bin/env python3
from __future__ import annotations

import re


ASSIGNMENT_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(r"(?i)\b(password|passwd|pwd|pw)(\s*[:=]\s*)(\S+)"),
        r"\1\2[REDACTED:PASSWORD]",
    ),
    (
        re.compile(r"(?i)\b(pin|otp|cvv|cvc)(\s*[:=]\s*)(\S+)"),
        r"\1\2[REDACTED:CODE]",
    ),
    (
        re.compile(r"(?i)\b(secret|token|api[_-]?key|access[_-]?key)(\s*[:=]\s*)(\S+)"),
        r"\1\2[REDACTED:SECRET]",
    ),
]

CARD_PATTERN = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")

ACCESS_KEY_PATTERN = re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b")
JWT_PATTERN = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")


class SensitiveContentError(ValueError):
    pass


def _luhn_valid(digits: str) -> bool:
    total = 0
    for index, char in enumerate(reversed(digits)):
        value = ord(char) - 48
        if index % 2 == 1:
            value *= 2
            if value > 9:
                value -= 9
        total += value
    return total % 10 == 0


def _redact_card(match: re.Match[str]) -> str:
    digits = re.sub(r"[ -]", "", match.group(0))
    # A bare 13-19 digit run is usually an order id, a timestamp or a snowflake.
    # Only redact when it actually satisfies the card checksum.
    if _luhn_valid(digits):
        return "[REDACTED:CARD]"
    return match.group(0)


def redact_sensitive_text(text: str) -> str:
    redacted = text
    for pattern, replacement in ASSIGNMENT_PATTERNS:
        redacted = pattern.sub(replacement, redacted)
    redacted = CARD_PATTERN.sub(_redact_card, redacted)
    redacted = ACCESS_KEY_PATTERN.sub("[REDACTED:KEY]", redacted)
    redacted = JWT_PATTERN.sub("[REDACTED:TOKEN]", redacted)
    return redacted


def contains_sensitive_text(text: str) -> bool:
    return redact_sensitive_text(text) != text


def require_safe_or_confirmed(text: str, *, allow_redacted_write: bool, field_name: str) -> str:
    redacted = redact_sensitive_text(text)
    if redacted == text:
        return text
    if allow_redacted_write:
        return redacted
    raise SensitiveContentError(
        f"Sensitive content detected in {field_name}. Refusing raw write. "
        f"Review the redacted value and rerun with --allow-redacted-write if you want to save it: {redacted}"
    )
