"""Goi F01/F02/F03-F04 cua tuan 4/5/6. Gateway khong viet lai workflow."""

from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Any, Iterator

import psycopg
from fastapi.testclient import TestClient

from config import DATABASE_URL
from isolate import use_week
from usage import capture_usage

os.environ.setdefault("JIRA_INPROCESS", "1")

_W6_CLIENT: TestClient | None = None


def ask(question: str, project_id: str, requested_project: str | None, top_k: int) -> dict[str, Any]:
    with capture_usage():
        with use_week(4):
            from llm import LLMError
            from rag import ask as rag_ask

            try:
                resp = rag_ask(
                    question=question,
                    project_id=project_id,
                    requested_project=requested_project,
                    top_k=top_k,
                )
            except LLMError as err:
                return {"_http_status": err.status_code, "detail": err.message}
            return resp.model_dump(mode="json")


def analyze_sprint(project_id: str, sprint_id: int, as_of: str | None) -> dict[str, Any]:
    with capture_usage():
        with use_week(5):
            from datetime import date

            from agent import AgentError, analyze_sprint as run

            parsed = date.fromisoformat(as_of) if as_of else None
            try:
                resp = run(project_id, sprint_id, parsed)
            except AgentError as err:
                return {"_http_status": err.status_code, "detail": err.message}
            return resp.model_dump(mode="json")


def run_agent(request: str, project_id: str, as_of: str | None) -> dict[str, Any]:
    with capture_usage():
        with use_week(5):
            from datetime import date

            from agent import AgentError, run_agent as run

            parsed = date.fromisoformat(as_of) if as_of else None
            try:
                resp = run(request, project_id, parsed)
            except AgentError as err:
                return {"_http_status": err.status_code, "detail": err.message}
            return resp.model_dump(mode="json")


def probe_tool(name: str, args: dict[str, Any], project_id: str) -> dict[str, Any]:
    with use_week(5):
        from tools import (
            JiraRunContext,
            invoke_get_issue_details,
            invoke_get_project_info,
            invoke_get_sprint_issues,
        )

        ctx = JiraRunContext(allowed_project=project_id)
        if name == "get_project_info":
            result = invoke_get_project_info(ctx, str(args.get("project_key") or ""))
        elif name == "get_sprint_issues":
            result = invoke_get_sprint_issues(
                ctx,
                str(args.get("project_key") or ""),
                args.get("sprint_id"),  # type: ignore[arg-type]
            )
        elif name == "get_issue_details":
            result = invoke_get_issue_details(ctx, str(args.get("issue_key") or ""))
        else:
            return {"status": "error", "reason": "unknown tool", "_http_status": 422}
        traces = [trace.model_dump() for trace in ctx.traces]
        http_status = 200
        if result.get("status") == "error":
            http_status = 422
        elif result.get("status") == "denied":
            http_status = 403
        return {"result": result, "traces": traces, "_http_status": http_status}


def _week6_client() -> TestClient:
    """Goi khi week 6 dang active tren sys.modules."""
    global _W6_CLIENT
    if _W6_CLIENT is None:
        import main as week6_main

        _W6_CLIENT = TestClient(week6_main.app)
    return _W6_CLIENT


@contextmanager
def _report_lock(path: str) -> Iterator[None]:
    """Mot report chi duoc mot worker doi trang thai tai mot thoi diem (tranh gui/duyet trung)."""
    parts = path.strip("/").split("/")
    keys = ["w6:init"] if _W6_CLIENT is None else []
    if len(parts) > 2:
        keys.append(f"w6:{parts[1]}")
    if not keys:
        yield
        return
    # Lay khoa Postgres truoc khoa cua use_week de hai loai khoa khong cho nhau.
    with psycopg.connect(DATABASE_URL) as conn:
        for key in keys:
            conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (key,))
        yield


def week6_request(
    method: str,
    path: str,
    project_id: str,
    *,
    json: dict | None = None,
    inject: str | None = None,
) -> tuple[int, Any]:
    headers = {"X-Allowed-Project": project_id}
    if inject:
        headers["X-W6-Inject"] = inject
        os.environ["W6_ALLOW_INJECT"] = "1"
    with _report_lock(path), capture_usage():
        with use_week(6):
            client = _week6_client()
            response = client.request(method, path, json=json, headers=headers)
            try:
                payload = response.json()
            except Exception:
                payload = {"detail": response.text}
            return response.status_code, payload


def reset_reports() -> None:
    with use_week(6):
        import main as week6_main
        from store import Store

        store = week6_main.store
        if getattr(store.conn, "closed", False):
            week6_main.store = Store()
            store = week6_main.store
        try:
            store.reset()
        except Exception:
            week6_main.store = Store()
            week6_main.store.reset()
