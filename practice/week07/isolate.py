"""Nap module tuan 4/5/6 trong process ma khong de config/schemas de len nhau."""

from __future__ import annotations

import sys
import threading
from contextlib import contextmanager
from pathlib import Path

WEEK07 = Path(__file__).resolve().parent
PRACTICE = WEEK07.parent
WEEK_DIRS = {
    4: PRACTICE / "week04",
    5: PRACTICE / "week05",
    6: PRACTICE / "week06",
    7: WEEK07,
}
TRACKED = (
    "config",
    "schemas",
    "health",
    "llm",
    "main",
    "rag",
    "agent",
    "tools",
    "jira_client",
    "retrieval",
    "keyword_search",
    "query_rewrite",
    "rerank",
    "rrf",
    "w3_bridge",
    "w4_bridge",
    "w5_bridge",
    "fetch_docs",
    "fetch_sprint",
    "draft_report",
    "approval",
    "store",
    "workflow",
    "auth",
    "redact",
    "telemetry",
    "policy",
    "backends",
    "isolate",
    "search",
    "db",
    "embeddings",
    "chunking",
)
_LOCK = threading.RLock()


def _origin(mod) -> str:
    return (getattr(mod, "__file__", "") or "").replace("\\", "/")


def _week_of(mod) -> int | None:
    origin = _origin(mod)
    for week, path in WEEK_DIRS.items():
        marker = str(path).replace("\\", "/")
        if marker in origin:
            return week
    if "/week03/" in origin:
        return 3
    return None


def _stash_others(active: int) -> dict:
    saved = {}
    for name in TRACKED:
        mod = sys.modules.get(name)
        if mod is None:
            continue
        week = _week_of(mod)
        if week is None or week == active:
            continue
        saved[name] = sys.modules.pop(name)
        sys.modules[f"_iso{week}_{name}"] = mod
    for name in TRACKED:
        stashed = sys.modules.get(f"_iso{active}_{name}")
        if stashed is not None:
            sys.modules[name] = stashed
    return saved


def _restore(active: int, saved: dict) -> None:
    for name in TRACKED:
        mod = sys.modules.get(name)
        if mod is not None and _week_of(mod) == active:
            sys.modules[f"_iso{active}_{name}"] = sys.modules.pop(name)
    sys.modules.update(saved)
    w7 = str(WEEK07)
    if w7 in sys.path:
        sys.path.remove(w7)
    sys.path.insert(0, w7)


@contextmanager
def use_week(week: int):
    path = str(WEEK_DIRS[week])
    with _LOCK:
        saved = _stash_others(week)
        if path in sys.path:
            sys.path.remove(path)
        sys.path.insert(0, path)
        try:
            yield
        finally:
            if path in sys.path:
                sys.path.remove(path)
            _restore(week, saved)
