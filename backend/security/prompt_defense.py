"""Prompt-injection defenses and untrusted external text sanitization."""
from __future__ import annotations

import re

_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions?", re.IGNORECASE),
    re.compile(r"disregard\s+(all\s+)?(system|developer|previous)\s+prompts?", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(in\s+)?(developer|jailbreak|unrestricted)\s+mode", re.IGNORECASE),
    re.compile(r"<\s*/?\s*(system|assistant|tool_call|function_call)\s*>", re.IGNORECASE),
]


def detect_prompt_injection(text: str) -> list[str]:
    """Return list of matched prompt-injection indicators in untrusted text."""
    if not text:
        return []
    hits: list[str] = []
    for pat in _INJECTION_PATTERNS:
        if pat.search(text):
            hits.append(pat.pattern)
    return hits


def sanitize_untrusted_text(text: str, max_length: int = 20000) -> str:
    """Clean control chars, neutralize prompt-injection directives, and bound length."""
    if not text:
        return ""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    for pat in _INJECTION_PATTERNS:
        cleaned = pat.sub("[UNTRUSTED_DIRECTIVE_NEUTRALIZED]", cleaned)
    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length] + "...[truncated]"
    return cleaned.strip()


def wrap_untrusted_data(label: str, text: str) -> str:
    """Wrap sanitized external content inside explicit data boundaries for AI prompts."""
    safe = sanitize_untrusted_text(text)
    return f"<untrusted_data source=\"{label}\">\n{safe}\n</untrusted_data>"
