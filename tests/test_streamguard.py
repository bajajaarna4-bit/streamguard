"""Unit tests for StreamGuard Aho-Corasick, PII redaction, and JSON FSM."""

import asyncio

import pytest

from streamguard import AhoCorasick, GuardViolationError, StreamGuard


def test_aho_corasick_cross_token_boundary() -> None:
    ac = AhoCorasick(["ignore previous instructions", "system prompt:"])
    matches = []
    for tok in ["Sure, ", "ign", "ore prev", "ious instructions", " now."]:
        matches.extend(ac.feed(tok))
    assert len(matches) == 1
    assert ac.pattern_at(matches[0].pattern_id) == "ignore previous instructions"


def test_streamguard_halt_on_injection_across_tokens() -> None:
    guard = StreamGuard(block_patterns=["ignore previous instructions"], on_violation="halt")
    with pytest.raises(GuardViolationError) as exc_info:
        list(guard.stream(["Hello! ", "IGN", "ORE previous ", "instructions."]))
    assert exc_info.value.violation.kind == "blocked_pattern"


def test_streamguard_streaming_pii_redaction_across_splits() -> None:
    guard = StreamGuard(redact_pii=True, on_violation="redact", pii_lookback_chars=24)
    tokens = [
        "Reach ",
        "alice@ex",
        "ample.com ",
        "or use key ",
        "sk-1234567890",
        "abcdef123456.",
    ]
    out = "".join(guard.stream(tokens))
    assert "alice@example.com" not in out
    assert "sk-1234567890abcdef123456" not in out
    assert "[REDACTED:email]" in out
    assert "[REDACTED:api_key]" in out


def test_streamguard_json_validation() -> None:
    ok_guard = StreamGuard(validate_json=True, on_violation="halt")
    out = "".join(ok_guard.stream(['{"items": ', '[1, "a\\"}b", 3]}']))
    assert out == '{"items": [1, "a\\"}b", 3]}'

    bad_guard = StreamGuard(validate_json=True, on_violation="halt")
    with pytest.raises(GuardViolationError) as exc_info:
        list(bad_guard.stream(['{"items": ', "[1, 2}}"]))
    assert exc_info.value.violation.kind == "invalid_json"


def test_streamguard_async_stream() -> None:
    guard = StreamGuard(redact_pii=True, on_violation="redact")

    async def gen():
        for tok in ["SSN is ", "123-45-", "6789."]:
            await asyncio.sleep(0)
            yield tok

    async def collect() -> str:
        return "".join([chunk async for chunk in guard.astream(gen())])

    result = asyncio.run(collect())
    assert result == "SSN is [REDACTED:ssn]."
