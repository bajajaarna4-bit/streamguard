"""StreamGuard: Ultra-fast streaming LLM guardrails."""

from streamguard.automaton import NATIVE_LIB, AhoCorasick, PatternMatch
from streamguard.guard import GuardViolation, GuardViolationError, StreamGuard
from streamguard.validators import DEFAULT_PII_RULES, PiiRule, StreamingJsonValidator

__all__ = [
    "DEFAULT_PII_RULES",
    "NATIVE_LIB",
    "AhoCorasick",
    "GuardViolation",
    "GuardViolationError",
    "PatternMatch",
    "PiiRule",
    "StreamGuard",
    "StreamingJsonValidator",
]

__version__ = "0.1.0"
