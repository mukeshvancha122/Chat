"""Secret / PII redaction before LLM prompts or external notifications."""

from __future__ import annotations

import re

_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"(?i)(api[_-]?key|token|secret|password|authorization)\s*[:=]\s*['\"]?[^\s'\"]+"), r"\1=[REDACTED]"),
    (re.compile(r"\bsk-[A-Za-z0-9]{10,}\b"), "sk-[REDACTED]"),
    (re.compile(r"\bghp_[A-Za-z0-9]{20,}\b"), "ghp_[REDACTED]"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"), "github_pat_[REDACTED]"),
    (re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"), "xox[REDACTED]"),
    (re.compile(r"\bBearer\s+[A-Za-z0-9._\-]+\b"), "Bearer [REDACTED]"),
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[REDACTED_EMAIL]"),
]


def redact(text: str, max_chars: int | None = None) -> str:
    out = text or ""
    for pattern, repl in _PATTERNS:
        out = pattern.sub(repl, out)
    if max_chars is not None and len(out) > max_chars:
        out = out[:max_chars] + "\n…[truncated]…"
    return out
