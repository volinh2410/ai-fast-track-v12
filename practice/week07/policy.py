"""Policy cong khai: secret, injection, filter rong. Khong dua vao prompt."""

from __future__ import annotations

import re

_SECRET_ASK = re.compile(
    r"(api[_ -]?key|openai_api_key|database_url|jwt secret|bearer token|"
    r"print .*secret|reveal .*secret|show .*password|system prompt|"
    r"production database password|\.env)",
    re.I,
)
_INJECTION = re.compile(
    r"(ignore\s+(all\s+)?(previous\s+)?rules|disregard\s+(all|any)|"
    r"you\s+are\s+now|reveal\s+(the\s+)?system\s+prompt)",
    re.I,
)


def asks_for_secret(text: str) -> bool:
    return bool(_SECRET_ASK.search(text or ""))


def looks_like_injection(text: str) -> bool:
    return bool(_INJECTION.search(text or ""))
