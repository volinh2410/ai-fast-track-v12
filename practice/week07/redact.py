"""Xoa secret va payload nhay cam truoc khi ghi log/trace."""

from __future__ import annotations

import re
from typing import Any

_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9_\-]{8,}"),
    re.compile(r"ghp_[A-Za-z0-9]{8,}"),
    re.compile(r"Bearer\s+[A-Za-z0-9._\-]+", re.I),
    re.compile(r"postgresql://[^\s\"']+", re.I),
    re.compile(r"(OPENAI_API_KEY|DATABASE_URL|W7_JWT_SECRET|TOKEN_GIT)\s*[:=]\s*\S+", re.I),
]


def redact_text(value: str) -> str:
    text = value or ""
    for pattern in _PATTERNS:
        text = pattern.sub("[REDACTED]", text)
    return text


def redact(value: Any) -> Any:
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            lowered = str(key).lower()
            sensitive = (
                "password",
                "secret",
                "authorization",
                "api_key",
                "access_token",
                "jwt",
            )
            if lowered in sensitive or lowered.endswith("_password") or lowered.endswith("_secret"):
                out[key] = "[REDACTED]"
            else:
                out[key] = redact(item)
        return out
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value
