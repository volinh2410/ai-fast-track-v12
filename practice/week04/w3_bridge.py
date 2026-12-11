"""Nap module tuan 3 ma khong de `schemas`/`config` week03 de len week04."""

from __future__ import annotations

import sys
from pathlib import Path

WEEK03 = Path(__file__).resolve().parents[1] / "week03"
_READY = False
search_fn = None  # type: ignore
_mods: dict = {}


def _stash(name: str) -> None:
    if name in sys.modules:
        sys.modules[f"_w3_{name}"] = sys.modules.pop(name)


def load() -> None:
    global _READY, search_fn, _mods
    if _READY:
        return

    w3 = str(WEEK03)
    saved = {}
    for name in ("config", "schemas", "db", "embeddings", "search", "chunking"):
        mod = sys.modules.get(name)
        if mod is None:
            continue
        origin = (getattr(mod, "__file__", "") or "").replace("\\", "/")
        if "/week04/" in origin or origin.endswith("/week04"):
            saved[name] = sys.modules.pop(name)

    inserted = False
    if w3 not in sys.path:
        sys.path.insert(0, w3)
        inserted = True
    try:
        # Import du deps (search khong keo chunking) roi stash ten _w3_*.
        import chunking as _chunking  # noqa: F401,WPS433
        import config as _config  # noqa: F401,WPS433
        import db as _db  # noqa: F401,WPS433
        import embeddings as _embeddings  # noqa: F401,WPS433
        import schemas as _schemas  # noqa: F401,WPS433
        from search import search as _search  # noqa: WPS433

        search_fn = _search
        for name in ("config", "schemas", "db", "embeddings", "search", "chunking"):
            _stash(name)
        _mods = {
            "config": sys.modules["_w3_config"],
            "db": sys.modules["_w3_db"],
            "embeddings": sys.modules["_w3_embeddings"],
            "chunking": sys.modules["_w3_chunking"],
            "search": sys.modules["_w3_search"],
            "schemas": sys.modules["_w3_schemas"],
        }
    finally:
        if inserted and w3 in sys.path:
            sys.path.remove(w3)
        sys.modules.update(saved)

    _READY = True


def search(question: str, project_id: str, top_k: int = 5):
    load()
    assert search_fn is not None
    return search_fn(question, project_id, top_k=top_k)


def week03():
    """Tra ve cac module tuan 3 da stash (db, embeddings, chunking, config)."""
    load()
    return _mods
