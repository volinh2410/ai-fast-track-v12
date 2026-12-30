"""Latency, token uoc tinh, cost, tool trace. Ghi jsonl da redact."""

from __future__ import annotations

import json
import threading
import time
import uuid
from typing import Any

from config import OPENAI_MODEL, PROMPT_VERSION, TRACES_DIR, cost_rates
from redact import redact

_LOCK = threading.Lock()
_KEEP = 200
_TAIL_BYTES = 1_000_000


def new_request_id() -> str:
    return uuid.uuid4().hex[:16]


def estimate_tokens(text: str) -> int:
    return max(0, (len(text or "") + 3) // 4)


def estimate_cost(
    prompt_tokens: int,
    completion_tokens: int,
    cached_tokens: int = 0,
    model: str | None = None,
) -> float:
    input_rate, output_rate, cached_rate = cost_rates(model or OPENAI_MODEL)
    cached = max(0, min(int(cached_tokens or 0), int(prompt_tokens or 0)))
    uncached = max(0, int(prompt_tokens or 0) - cached)
    return round(
        (uncached / 1000.0) * input_rate
        + (cached / 1000.0) * cached_rate
        + (int(completion_tokens or 0) / 1000.0) * output_rate,
        6,
    )


def record(event: dict[str, Any]) -> dict[str, Any]:
    clean = redact(event)
    TRACES_DIR.mkdir(parents=True, exist_ok=True)
    line = (json.dumps(clean, ensure_ascii=True) + "\n").encode("ascii")
    # Ghi ca dong trong mot lan append de dong cua hai worker khong tron vao nhau.
    with _LOCK, (TRACES_DIR / "traces.jsonl").open("ab", buffering=0) as handle:
        handle.write(line)
    return clean


def recent(limit: int = 50) -> list[dict[str, Any]]:
    """Doc cuoi file dung chung, nen worker nao tra loi cung ra cung ket qua."""
    path = TRACES_DIR / "traces.jsonl"
    if not path.exists():
        return []
    with path.open("rb") as handle:
        size = handle.seek(0, 2)
        handle.seek(max(0, size - _TAIL_BYTES))
        lines = handle.read().splitlines()
    if size > _TAIL_BYTES:
        lines = lines[1:]
    rows: list[dict[str, Any]] = []
    for line in lines[-limit:]:
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    return rows


def snapshot_metrics() -> dict[str, Any]:
    rows = recent(_KEEP)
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
