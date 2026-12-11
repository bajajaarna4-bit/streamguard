"""High-level StreamGuard API for sync/async token stream inspection and redaction."""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterable, Iterator
from dataclasses import dataclass
from typing import Literal

from streamguard.automaton import AhoCorasick
from streamguard.validators import DEFAULT_PII_RULES, PiiRule, StreamingJsonValidator


@dataclass(frozen=True, slots=True)
class GuardViolation:
    """Details of a detected guardrail violation."""

    kind: Literal["blocked_pattern", "pii", "invalid_json"]
    rule: str
    detail: str


class GuardViolationError(RuntimeError):
    """Raised immediately when `on_violation='halt'` triggers."""

    def __init__(self, violation: GuardViolation) -> None:
        self.violation = violation
        super().__init__(f"[{violation.kind}] {violation.rule}: {violation.detail}")


class StreamGuard:
    """Incremental streaming guardrail for LLM token streams."""

    def __init__(
        self,
        *,
        block_patterns: Iterable[str] = (),
        redact_pii: bool = False,
        pii_rules: Iterable[PiiRule] = DEFAULT_PII_RULES,
        validate_json: bool = False,
        on_violation: Literal["halt", "redact", "flag"] = "halt",
        pii_lookback_chars: int = 64,
    ) -> None:
        self.on_violation = on_violation
        self.redact_pii = redact_pii
        self.pii_rules = tuple(pii_rules)
        self.validate_json = validate_json
        self._lookback = max(16, pii_lookback_chars)

        self._ac = AhoCorasick(list(block_patterns), case_sensitive=False)
        self._json_validator = StreamingJsonValidator() if validate_json else None
        self._pii_buffer = ""
        self.violations: list[GuardViolation] = []

    def reset(self) -> None:
        """Reset all stateful automata for a fresh stream."""
        self._ac.reset()
        if self._json_validator is not None:
            self._json_validator.reset()
        self._pii_buffer = ""
        self.violations.clear()

    def _record_violation(self, violation: GuardViolation) -> None:
        self.violations.append(violation)
        if self.on_violation == "halt":
            raise GuardViolationError(violation)

    def _apply_pii(self, text: str) -> str:
        out = text
        for rule in self.pii_rules:
            if rule.pattern.search(out):
                self._record_violation(
                    GuardViolation(kind="pii", rule=rule.name, detail=f"Matched {rule.name}")
                )
                if self.on_violation == "redact":
                    out = rule.pattern.sub(rule.mask, out)
        return out

    def feed(self, chunk: str) -> str:
        """Inspect a single token/chunk and return safe text ready to emit."""
        if not chunk:
            return ""

        for match in self._ac.feed(chunk):
            pat = self._ac.pattern_at(match.pattern_id)
            self._record_violation(
                GuardViolation(
                    kind="blocked_pattern",
                    rule=pat,
                    detail=f"Pattern {pat!r} matched at offset {match.end_offset}",
                )
            )
            if self.on_violation == "redact":
                chunk = chunk.replace(pat, "[REDACTED]")

        if self._json_validator is not None:
            if err := self._json_validator.feed(chunk):
                self._record_violation(
                    GuardViolation(kind="invalid_json", rule="json_fsm", detail=err)
                )

        if not self.redact_pii:
            return chunk

        self._pii_buffer += chunk
        if len(self._pii_buffer) <= self._lookback:
            return ""

        split_at = len(self._pii_buffer) - self._lookback
        # Avoid splitting mid-token on non-whitespace boundaries when possible
        while split_at > 0 and not self._pii_buffer[split_at - 1].isspace():
            split_at -= 1
        if split_at == 0:
            return ""

        ready = self._pii_buffer[:split_at]
        self._pii_buffer = self._pii_buffer[split_at:]
        return self._apply_pii(ready)

    def flush(self) -> str:
        """Flush any buffered lookback text at the end of the stream."""
        if not self._pii_buffer:
            return ""
        tail = self._pii_buffer
        self._pii_buffer = ""
        return self._apply_pii(tail)

    def stream(self, chunks: Iterable[str]) -> Iterator[str]:
        """Wrap any synchronous token iterator with streaming guardrails."""
        self.reset()
        for chunk in chunks:
            emitted = self.feed(chunk)
            if emitted:
                yield emitted
        tail = self.flush()
        if tail:
            yield tail

    async def astream(self, chunks: AsyncIterator[str]) -> AsyncIterator[str]:
        """Wrap any async token iterator with streaming guardrails."""
        self.reset()
        async for chunk in chunks:
            emitted = self.feed(chunk)
            if emitted:
                yield emitted
        tail = self.flush()
        if tail:
            yield tail
