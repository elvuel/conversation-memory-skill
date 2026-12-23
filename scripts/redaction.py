#!/usr/bin/env python3
from __future__ import annotations

import re


# A label may be prefixed (GITHUB_TOKEN, db_password) and may be quoted on both
# sides (`"password": "hunter2"`). `\b` alone blocked every prefixed env-var name,
# because `_` is a word character and so never presents a boundary before TOKEN.
# The value class stops at whitespace, quote, comma or semicolon so a JSON dump
# does not swallow the rest of the line.
_LABEL = r"([A-Za-z0-9_]*)(%s)(\s*[\"']?\s*[:=]\s*)([\"']?[^\s\"',;]+)"
_ASSIGNMENT_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(rf"(?i)\b{_LABEL % r'password|passwd|pwd|pw'}"),
        r"\1\2\3[REDACTED:PASSWORD]",
    ),
    (
        re.compile(rf"(?i)\b{_LABEL % r'pin|otp|cvv|cvc'}"),
        r"\1\2\3[REDACTED:CODE]",
    ),
    (
        re.compile(rf"(?i)\b{_LABEL % r'secret|token|api[_-]?key|access[_-]?key'}"),
        r"\1\2\3[REDACTED:SECRET]",
    ),
]

# Prose form. "the password is hunter2" carries no `:` or `=`, so every
# assignment pattern above missed it, and it is the most common way a credential
# reaches a bullet.
PROSE_PATTERN = re.compile(
    r"(?i)\b(password|pin|otp|secret|token|api[_-]?key|access[_-]?key)\s+(?:is|was)\s+(\S+)"
)

# Shape-based, for values pasted with no label at all.
TOKEN_SHAPE_PATTERN = re.compile(r"\b(?:sk|ghp|gho|ghs|xox[baprs]|AIza)[A-Za-z0-9_-]{16,}\b")
URL_CREDENTIAL_PATTERN = re.compile(
    r"\b[A-Za-z][A-Za-z0-9+.-]*://[^\s/:@]+:[^\s@]+@[^\s]+"
)
PEM_PATTERN = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")

# The optional leading group is the card context. Without it a Luhn-valid order
# id was destroyed: the checksum gate only spares the ~90% that fail it.
CARD_PATTERN = re.compile(
    r"(?i)(?<!\d)((?:card|cc|pan)\b[\s:=]*)?(?:\d[ -]?){12,18}\d(?!\d)"
)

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
    digits = re.sub(r"[ -]", "", match.group(0)[len(match.group(1) or "") :])
    # A bare 13-19 digit run is usually an order id, a timestamp or a snowflake.
    # Redact only on a card word, or on a 16-digit run in a Visa/Mastercard range.
    labelled = bool(match.group(1))
    plausible = len(digits) == 16 and digits[0] in "45"
    if _luhn_valid(digits) and (labelled or plausible):
        return (match.group(1) or "") + "[REDACTED:CARD]"
    return match.group(0)


def redact_sensitive_text(text: str) -> str:
    redacted = text
    for pattern, replacement in _ASSIGNMENT_PATTERNS:
        redacted = pattern.sub(replacement, redacted)
    redacted = PROSE_PATTERN.sub(r"\1 is [REDACTED:SECRET]", redacted)
    redacted = CARD_PATTERN.sub(_redact_card, redacted)
    redacted = URL_CREDENTIAL_PATTERN.sub("[REDACTED:URL]", redacted)
    redacted = PEM_PATTERN.sub("[REDACTED:KEY]", redacted)
    redacted = ACCESS_KEY_PATTERN.sub("[REDACTED:KEY]", redacted)
    redacted = JWT_PATTERN.sub("[REDACTED:TOKEN]", redacted)
    redacted = TOKEN_SHAPE_PATTERN.sub("[REDACTED:TOKEN]", redacted)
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