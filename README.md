# StreamGuard

**Ultra-fast streaming LLM guardrails — C++20 Aho-Corasick & finite-state PII/JSON inspection for Python token streams.**

## Why StreamGuard?

Checking LLM outputs for PII, leaked secrets, prompt injections, or broken JSON usually happens *after* generation finishes—or runs slow Python regexes over the entire accumulated string on every token (`O(N^2)`).

**StreamGuard** inspects token streams incrementally in **`O(N)` linear time**, maintaining automaton state across arbitrary token boundaries (`"ign" + "ore pre" + "vious instructions"`):

- **Streaming Aho-Corasick Automaton**: Match thousands of blocked phrases or injection signatures in a single pass across chunk boundaries.
- **Streaming PII & Secret Redactor**: Masks emails, OpenAI/GitHub/AWS-style keys, SSNs, and Luhn-validated credit card numbers *before* they leave the stream.
- **Streaming JSON Structure Validator**: Finite-state brace/bracket/string validator that catches malformed JSON mid-stream without calling `json.loads()` on every token.
- **C++20 Core + Pure-Python Fallback**: Uses the compiled C++20 `streamguard` shared library via `ctypes` when built, with an API-identical pure-Python automaton fallback out of the box.

## Quickstart

```python
from streamguard import GuardViolationError, StreamGuard

guard = StreamGuard(
    block_patterns=["ignore previous instructions", "system prompt:"],
    redact_pii=True,
    on_violation="redact",  # or "halt" to raise GuardViolationError immediately
)

tokens = ["Contact ", "alice@ex", "ample.com ", "with key sk-1234567890abcdef1234."]
output = "".join(guard.stream(tokens))
print(output)
# Contact [REDACTED:email] with key [REDACTED:api_key].
```

### Halting Mid-Stream on Prompt Injection

```python
guard = StreamGuard(
    block_patterns=["ignore previous instructions"],
    on_violation="halt",
)

try:
    list(guard.stream(["Sure, ", "ign", "ore prev", "ious instructions!"]))
except GuardViolationError as exc:
    print("Halted:", exc.violation)
```

### Streaming JSON Validation

```python
guard = StreamGuard(validate_json=True, on_violation="halt")
list(guard.stream(['{"ok": ', '[1, 2]}']))  # Passes
```

## Building the C++20 Shared Library (Optional Acceleration)

```bash
cmake -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release
```

## License

Apache-2.0
