"""Latency, token uoc tinh, cost, tool trace. Ghi jsonl da redact."""

from __future__ import annotations

import json
import threading
import time
import uuid
from typing import Any

from config import COST_PER_1K_INPUT, COST_PER_1K_OUTPUT, OPENAI_MODEL, OUTPUT_DIR, PROMPT_VERSION
from redact import redact

_LOCK = threading.Lock()
_RECENT: list[dict[str, Any]] = []


def new_request_id() -> str:
    return uuid.uuid4().hex[:16]


def estimate_tokens(text: str) -> int:
    return max(0, (len(text or "") + 3) // 4)


def estimate_cost(prompt_tokens: int, completion_tokens: int) -> float:
    return round(
        (prompt_tokens / 1000.0) * COST_PER_1K_INPUT
        + (completion_tokens / 1000.0) * COST_PER_1K_OUTPUT,
        6,
    )


def record(event: dict[str, Any]) -> dict[str, Any]:
    clean = redact(event)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTPUT_DIR / "traces.jsonl"
    with _LOCK:
        _RECENT.append(clean)
        if len(_RECENT) > 200:
            del _RECENT[:-200]
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(clean, ensure_ascii=True) + "\n")
    return clean


def recent(limit: int = 50) -> list[dict[str, Any]]:
    with _LOCK:
        return list(_RECENT[-limit:])


def snapshot_metrics() -> dict[str, Any]:
    with _LOCK:
        rows = list(_RECENT)
    if not rows:
        return {
            "requests": 0,
            "avg_latency_ms": 0.0,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "estimated_cost_usd": 0.0,
        }
    return {
        "requests": len(rows),
        "avg_latency_ms": round(sum(r.get("latency_ms") or 0 for r in rows) / len(rows), 2),
        "prompt_tokens": sum(int(r.get("prompt_tokens") or 0) for r in rows),
        "completion_tokens": sum(int(r.get("completion_tokens") or 0) for r in rows),
        "estimated_cost_usd": round(sum(float(r.get("estimated_cost_usd") or 0) for r in rows), 6),
        "model": OPENAI_MODEL or "(unset)",
        "prompt_version": PROMPT_VERSION,
    }


class Timer:
    def __init__(self) -> None:
        self.started = time.perf_counter()

    def ms(self) -> float:
        return round((time.perf_counter() - self.started) * 1000.0, 2)
