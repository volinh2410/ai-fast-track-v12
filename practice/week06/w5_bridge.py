"""Goi tool Jira tuan 5 ma khong de module tuan 5 de len tuan 6."""

from __future__ import annotations

import os
import sys
from datetime import date
from pathlib import Path

WEEK05 = Path(__file__).resolve().parents[1] / "week05"
WEEK06 = Path(__file__).resolve().parent
_READY = False
_tools = None

_W5 = ("config", "schemas", "tools", "jira_client", "health")
_COLLIDE = ("config", "schemas", "health")


def _origin(mod) -> str:
    return (getattr(mod, "__file__", "") or "").replace("\\", "/")


def load() -> None:
    global _READY, _tools
    if _READY:
        return

    if not (os.getenv("JIRA_INPROCESS") or "").strip():
        os.environ["JIRA_INPROCESS"] = "1"

    saved = {}
    for name in _COLLIDE:
        mod = sys.modules.get(name)
        if mod is None:
            continue
        origin = _origin(mod)
        if "/week06/" in origin or origin.endswith("/week06"):
            saved[name] = sys.modules.pop(name)

    w5 = str(WEEK05)
    inserted = False
    if w5 not in sys.path:
        sys.path.insert(0, w5)
        inserted = True
    try:
        import tools as tools_mod

        _tools = tools_mod
        for name in _W5:
            if name in sys.modules and "/week05/" in _origin(sys.modules[name]):
                sys.modules[f"_w5_{name}"] = sys.modules.pop(name)
    finally:
        if inserted and w5 in sys.path:
            sys.path.remove(w5)
        sys.modules.update(saved)
        w6 = str(WEEK06)
        if w6 in sys.path:
            sys.path.remove(w6)
        sys.path.insert(0, w6)

    _READY = True


def _activate_week05() -> dict:
    saved = {}
    for name in _COLLIDE:
        mod = sys.modules.get(name)
        if mod is not None:
            saved[name] = mod
            sys.modules.pop(name)
    for name in _W5:
        stashed = sys.modules.get(f"_w5_{name}")
        if stashed is not None:
            sys.modules[name] = stashed
    w5 = str(WEEK05)
    if w5 in sys.path:
        sys.path.remove(w5)
    sys.path.insert(0, w5)
    return saved


def _restore(saved: dict) -> None:
    for name in _W5:
        sys.modules.pop(name, None)
    sys.modules.update(saved)
    w5 = str(WEEK05)
    if w5 in sys.path:
        sys.path.remove(w5)
    w6 = str(WEEK06)
    if w6 in sys.path:
        sys.path.remove(w6)
    sys.path.insert(0, w6)


def get_sprint_issues(
    project_id: str,
    sprint_id: int,
    as_of: date,
    *,
    force_timeout: bool = False,
) -> tuple[dict, list[dict], int]:
    load()
    assert _tools is not None
    saved = _activate_week05()
    jira_client = sys.modules.get("jira_client") or sys.modules.get("_w5_jira_client")
    attempts = {"n": 0}
    original_get = None
    original_sleep = None
    client = None
    try:
        if force_timeout:
            import httpx

            client = jira_client._client()
            original_get = client.get
            original_sleep = jira_client._sleep

            def _timeout(*_args, **_kwargs):
                attempts["n"] += 1
                raise httpx.TimeoutException("injected jira timeout")

            client.get = _timeout
            jira_client._sleep = lambda *_args, **_kwargs: None

        ctx = _tools.JiraRunContext(allowed_project=project_id, as_of=as_of)
        result = _tools.invoke_get_sprint_issues(ctx, project_id, sprint_id)
        traces = [trace.model_dump() for trace in ctx.traces]
        return result, traces, attempts["n"] or 1
    finally:
        if client is not None and original_get is not None:
            client.get = original_get
        if jira_client is not None and original_sleep is not None:
            jira_client._sleep = original_sleep
        _restore(saved)
