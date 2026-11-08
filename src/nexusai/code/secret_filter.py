"""Secret and credential scanner to prevent sensitive tokens from leaking into code intelligence."""

from __future__ import annotations

import re
from typing import List, Tuple

# Common patterns for API keys, private keys, tokens, and credentials
SECRET_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    ("AWS Access Key", re.compile(r"\b(AKIA[0-9A-Z]{16})\b")),
    ("Generic Private Key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("GitHub Token", re.compile(r"\b(gh[pousr]_[0-9a-zA-Z]{36,255})\b")),
    ("OpenAI/OpenRouter Key", re.compile(r"\b(sk-[a-zA-Z0-9]{20,64}|sk-or-v1-[a-zA-Z0-9]{64})\b")),
    ("Slack Token", re.compile(r"\b(xox[baprs]-[0-9a-zA-Z]{10,48})\b")),
    ("NexusAI API Key", re.compile(r"\b(nx_live_[0-9a-zA-Z_-]{32,64})\b")),
    (
        "Generic Password/Secret Assignment",
        re.compile(
            r"""(?i)(?:password|secret|api[_-]?key|access[_-]?token|auth[_-]?token)\s*[:=]\s*["']([^"']{8,})["']"""
        ),
    ),
]


def contains_secret(content: str) -> bool:
    """Return True if content contains any detected secret or credential."""
    for _, pattern in SECRET_PATTERNS:
        if pattern.search(content):
            return True
    return False


def mask_secrets(content: str) -> str:
    """Mask detected secrets in content before transmitting or displaying."""
    masked = content
    for name, pattern in SECRET_PATTERNS:
        if name == "Generic Private Key":
            masked = pattern.sub("[REDACTED_PRIVATE_KEY]", masked)
        elif name == "Generic Password/Secret Assignment":
            masked = pattern.sub(r'\1: "[REDACTED_SECRET]"', masked)
        else:
            masked = pattern.sub("[REDACTED_KEY]", masked)
    return masked
