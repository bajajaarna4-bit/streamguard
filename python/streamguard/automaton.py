"""Streaming Aho-Corasick multi-pattern automaton (C++20 C-ABI with Python fallback)."""

from __future__ import annotations

import ctypes
import os
from collections import deque
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class PatternMatch:
    """A matched pattern emitted at a specific stream byte offset."""

    pattern_id: int
    end_offset: int
    length: int


class _MatchC(ctypes.Structure):
    _fields_ = [
        ("pattern_id", ctypes.c_size_t),
        ("end_offset", ctypes.c_size_t),
        ("length", ctypes.c_size_t),
    ]


def _load_native() -> ctypes.CDLL | None:
    candidates: list[Path] = []
    if env_lib := os.environ.get("STREAMGUARD_LIB"):
        candidates.append(Path(env_lib))
    root = Path(__file__).resolve().parents[2]
    for name in ("streamguard.dll", "libstreamguard.so", "libstreamguard.dylib"):
        candidates.extend([root / "build" / name, root / "build" / "Release" / name])
    for path in candidates:
        if path.is_file():
            lib = ctypes.CDLL(str(path))
            lib.sg_ac_create.restype = ctypes.c_void_p
            lib.sg_ac_destroy.argtypes = [ctypes.c_void_p]
            lib.sg_ac_add_pattern.argtypes = [
                ctypes.c_void_p,
                ctypes.c_char_p,
                ctypes.c_size_t,
                ctypes.c_size_t,
            ]
            lib.sg_ac_build.argtypes = [ctypes.c_void_p]
            lib.sg_ac_reset.argtypes = [ctypes.c_void_p]
            lib.sg_ac_feed.argtypes = [
                ctypes.c_void_p,
                ctypes.c_char_p,
                ctypes.c_size_t,
                ctypes.POINTER(_MatchC),
                ctypes.c_size_t,
            ]
            lib.sg_ac_feed.restype = ctypes.c_size_t
            return lib
    return None


NATIVE_LIB: ctypes.CDLL | None = _load_native()


class AhoCorasick:
    """Incremental O(N) multi-pattern matcher across arbitrary token boundaries."""

    def __init__(self, patterns: list[str] | None = None, *, case_sensitive: bool = False) -> None:
        self.case_sensitive = case_sensitive
        self._patterns: list[str] = []
        self._native_ptr: int | None = NATIVE_LIB.sg_ac_create() if NATIVE_LIB else None
        self._nodes: list[dict[int, int]] = [{}]
        self._fail: list[int] = [0]
        self._outputs: list[list[tuple[int, int]]] = [[]]
        self._built = False
        self._state = 0
        self._offset = 0

        if patterns:
            for pat in patterns:
                self.add_pattern(pat)
            self.build()

    @property
    def using_native(self) -> bool:
        return self._native_ptr is not None

    def add_pattern(self, pattern: str) -> int:
        """Add a pattern and return its pattern_id."""
        if not pattern:
            raise ValueError("Pattern must be non-empty")
        pid = len(self._patterns)
        self._patterns.append(pattern)
        norm = pattern if self.case_sensitive else pattern.lower()

        if self._native_ptr is not None and NATIVE_LIB is not None:
            raw = norm.encode("utf-8")
            NATIVE_LIB.sg_ac_add_pattern(self._native_ptr, raw, len(raw), pid)
            self._built = False
            return pid

        cur = 0
        for byte in norm.encode("utf-8"):
            nxt = self._nodes[cur].get(byte)
            if nxt is None:
                nxt = len(self._nodes)
                self._nodes[cur][byte] = nxt
                self._nodes.append({})
                self._fail.append(0)
                self._outputs.append([])
            cur = nxt
        self._outputs[cur].append((pid, len(norm.encode("utf-8"))))
        self._built = False
        return pid

    def build(self) -> None:
        """Compile failure links."""
        if self._native_ptr is not None and NATIVE_LIB is not None:
            NATIVE_LIB.sg_ac_build(self._native_ptr)
            self._built = True
            return

        queue: deque[int] = deque()
        for byte, child in self._nodes[0].items():
            self._fail[child] = 0
            queue.append(child)

        while queue:
            u = queue.popleft()
            for byte, v in self._nodes[u].items():
                f = self._fail[u]
                while f != 0 and byte not in self._nodes[f]:
                    f = self._fail[f]
                self._fail[v] = self._nodes[f].get(byte, 0)
                self._outputs[v].extend(self._outputs[self._fail[v]])
                queue.append(v)

        self._built = True

    def reset(self) -> None:
        """Reset automaton state for a new stream."""
        if self._native_ptr is not None and NATIVE_LIB is not None:
            NATIVE_LIB.sg_ac_reset(self._native_ptr)
        self._state = 0
        self._offset = 0

    def pattern_at(self, pattern_id: int) -> str:
        return self._patterns[pattern_id]

    def feed(self, chunk: str) -> list[PatternMatch]:
        """Feed a token/chunk incrementally and return any matches completed in this chunk."""
        if not self._patterns:
            return []
        if not self._built:
            self.build()

        norm = chunk if self.case_sensitive else chunk.lower()
        raw = norm.encode("utf-8")

        if self._native_ptr is not None and NATIVE_LIB is not None:
            max_out = max(64, len(raw) * 2)
            buf = (_MatchC * max_out)()
            total = NATIVE_LIB.sg_ac_feed(self._native_ptr, raw, len(raw), buf, max_out)
            count = min(int(total), max_out)
            return [
                PatternMatch(int(buf[i].pattern_id), int(buf[i].end_offset), int(buf[i].length))
                for i in range(count)
            ]

        matches: list[PatternMatch] = []
        for byte in raw:
            while self._state != 0 and byte not in self._nodes[self._state]:
                self._state = self._fail[self._state]
            self._state = self._nodes[self._state].get(byte, 0)
            self._offset += 1
            for pid, plen in self._outputs[self._state]:
                matches.append(PatternMatch(pid, self._offset, plen))
        return matches
