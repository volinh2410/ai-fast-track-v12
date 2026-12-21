"""Goi retrieval tuan 4 ma khong de config/schemas tuan 4 de len tuan 6."""

from __future__ import annotations

import sys
from pathlib import Path

WEEK04 = Path(__file__).resolve().parents[1] / "week04"
WEEK06 = Path(__file__).resolve().parent
_READY = False
_retrieve = None

_W4 = (
    "config",
    "schemas",
    "retrieval",
    "keyword_search",
    "query_rewrite",
    "rerank",
    "rrf",
    "w3_bridge",
)
_COLLIDE = ("config", "schemas", "health")


def _origin(mod) -> str:
    return (getattr(mod, "__file__", "") or "").replace("\\", "/")


def load() -> None:
    global _READY, _retrieve
    if _READY:
        return

    saved = {}
    for name in _COLLIDE:
        mod = sys.modules.get(name)
        if mod is None:
            continue
        if "/week06/" in _origin(mod) or _origin(mod).endswith("/week06"):
            saved[name] = sys.modules.pop(name)

    w4 = str(WEEK04)
    inserted = False
    if w4 not in sys.path:
        sys.path.insert(0, w4)
        inserted = True
    try:
        import retrieval as retrieval_mod

        _retrieve = retrieval_mod.retrieve_with_trace
        for name in _W4:
            if name in sys.modules and "/week04/" in _origin(sys.modules[name]):
                sys.modules[f"_w4_{name}"] = sys.modules.pop(name)
    finally:
        if inserted and w4 in sys.path:
            sys.path.remove(w4)
        sys.modules.update(saved)
        w6 = str(WEEK06)
        if w6 in sys.path:
            sys.path.remove(w6)
        sys.path.insert(0, w6)

    _READY = True


def _activate_week04() -> dict:
    saved = {}
    for name in _COLLIDE:
        mod = sys.modules.get(name)
        if mod is not None:
            saved[name] = mod
            sys.modules.pop(name)
    for name in ("config", "schemas"):
        stashed = sys.modules.get(f"_w4_{name}")
        if stashed is not None:
            sys.modules[name] = stashed
    w4 = str(WEEK04)
    if w4 in sys.path:
        sys.path.remove(w4)
    sys.path.insert(0, w4)
    return saved


def _restore(saved: dict) -> None:
    for name in ("config", "schemas"):
        sys.modules.pop(name, None)
    sys.modules.update(saved)
    w4 = str(WEEK04)
    if w4 in sys.path:
        sys.path.remove(w4)
    w6 = str(WEEK06)
    if w6 in sys.path:
        sys.path.remove(w6)
    sys.path.insert(0, w6)


def retrieve_with_trace(question: str, project_id: str, top_k: int = 5):
    load()
    assert _retrieve is not None
    saved = _activate_week04()
    try:
        return _retrieve(question, project_id, top_k=top_k)
    finally:
        _restore(saved)
