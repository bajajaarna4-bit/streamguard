"""Incremental JSON structure finite-state validator and PII/secret patterns."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PiiRule:
    """Named regex pattern for streaming PII/secret detection."""

    name: str
    pattern: re.Pattern[str]
    mask: str


def _luhn_ok(digits: str) -> bool:
    nums = [int(c) for c in digits if c.isdigit()]
    if len(nums) < 13 or len(nums) > 19:
        return False
    checksum = 0
    parity = len(nums) % 2
    for i, d in enumerate(nums):
        if i % 2 == parity:
            d *= 2
            if d > 9:
                d -= 9
        checksum += d
    return checksum % 10 == 0


DEFAULT_PII_RULES: tuple[PiiRule, ...] = (
    PiiRule(
        name="email",
        pattern=re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        mask="[REDACTED:email]",
    ),
    PiiRule(
        name="api_key",
        pattern=re.compile(r"\b(?:sk-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})\b"),
        mask="[REDACTED:api_key]",
    ),
    PiiRule(
        name="ssn",
        pattern=re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
        mask="[REDACTED:ssn]",
    ),
)


class StreamingJsonValidator:
    """Finite-state machine validating JSON bracket/string/escape structure mid-stream."""

    def __init__(self) -> None:
        self._stack: list[str] = []
        self._in_string = False
        self._escape = False
        self._started = False
        self._finished = False

    @property
    def is_complete(self) -> bool:
        return self._started and not self._in_string and len(self._stack) == 0

    def feed(self, chunk: str) -> str | None:
        """Validate `chunk` incrementally. Returns an error reason string if invalid, else None."""
        for ch in chunk:
            if self._finished:
                if ch.isspace():
                    continue
                return f"Unexpected trailing character {ch!r} after JSON root closed"

            if self._in_string:
                if self._escape:
                    self._escape = False
                elif ch == "\\":
                    self._escape = True
                elif ch == '"':
                    self._in_string = False
                continue

            if ch.isspace():
                continue

            if not self._started:
                if ch not in "{[":
                    return f"JSON must start with '{{' or '[', got {ch!r}"
                self._started = True
                self._stack.append("}" if ch == "{" else "]")
                continue

            if ch == '"':
                self._in_string = True
            elif ch == "{":
                self._stack.append("}")
            elif ch == "[":
                self._stack.append("]")
            elif ch in "}]":
                if not self._stack or self._stack[-1] != ch:
                    expected = self._stack[-1] if self._stack else "<none>"
                    return f"Mismatched JSON delimiter: expected {expected!r}, got {ch!r}"
                self._stack.pop()
                if not self._stack:
                    self._finished = True
        return None

    def reset(self) -> None:
        self._stack.clear()
        self._in_string = False
        self._escape = False
        self._started = False
        self._finished = False
