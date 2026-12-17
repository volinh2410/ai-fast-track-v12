"""Ba tool Jira chi doc. Auth nam trong application code, khong nam trong prompt."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from pydantic import ValidationError

from agents import RunContextWrapper, function_tool

import jira_client
from config import SPRINT_AS_OF
from health import analyze_sprint
from jira_client import JiraError
from schemas import (
    IssueDetailsArgs,
    IssueRecord,
    ProjectInfoArgs,
    SprintIssuesArgs,
    ToolTrace,
)


@dataclass
class JiraRunContext:
    allowed_project: str
    as_of: date = SPRINT_AS_OF
    traces: list[ToolTrace] = field(default_factory=list)
    source_issues: list[IssueRecord] = field(default_factory=list)
    health: Any = None
    denied: bool = False


def _trace(ctx: JiraRunContext, **kwargs: Any) -> None:
    ctx.traces.append(ToolTrace(**kwargs))


def _deny(ctx: JiraRunContext, name: str, args: dict[str, Any], reason: str) -> dict[str, Any]:
    ctx.denied = True
    _trace(ctx, name=name, args=args, blocked=True, error=reason, http_status=403)
    return {"status": "denied", "reason": reason}


def _error(ctx: JiraRunContext, name: str, args: dict[str, Any], err: JiraError) -> dict[str, Any]:
    blocked = err.status_code == 403
    if blocked:
        ctx.denied = True
    _trace(
        ctx,
        name=name,
        args=args,
        blocked=blocked,
        error=err.message,
        http_status=err.status_code,
    )
    status = "denied" if blocked else "error"
    return {"status": status, "reason": err.message, "http_status": err.status_code}


def _remember(ctx: JiraRunContext, rows: list[dict[str, Any]]) -> list[IssueRecord]:
    records = [IssueRecord.model_validate(row) for row in rows]
    seen = {i.issue_key for i in ctx.source_issues}
    for rec in records:
        if rec.issue_key not in seen:
            ctx.source_issues.append(rec)
            seen.add(rec.issue_key)
    return records


def invoke_get_project_info(ctx: JiraRunContext, project_key: str) -> dict[str, Any]:
    raw_args = {"project_key": project_key}
    try:
        args = ProjectInfoArgs(project_key=project_key)
    except ValidationError as exc:
        _trace(ctx, name="get_project_info", args=raw_args, blocked=True, error=str(exc), http_status=422)
        return {"status": "error", "reason": "malformed tool args", "detail": str(exc)}

    payload = args.model_dump()
    if args.project_key != ctx.allowed_project:
        return _deny(ctx, "get_project_info", payload, "cross-project tool call blocked")

    try:
        data = jira_client.get_project_info(args.project_key, ctx.allowed_project)
    except JiraError as err:
        return _error(ctx, "get_project_info", payload, err)

    _trace(ctx, name="get_project_info", args=payload, issue_keys=[], http_status=200)
    return {"status": "ok", "project": data}


def invoke_get_sprint_issues(
    ctx: JiraRunContext,
    project_key: str,
    sprint_id: int,
) -> dict[str, Any]:
    raw_args = {"project_key": project_key, "sprint_id": sprint_id}
    try:
        args = SprintIssuesArgs(project_key=project_key, sprint_id=sprint_id)
    except ValidationError as exc:
        _trace(ctx, name="get_sprint_issues", args=raw_args, blocked=True, error=str(exc), http_status=422)
        return {"status": "error", "reason": "malformed tool args", "detail": str(exc)}

    payload = args.model_dump()
    if args.project_key != ctx.allowed_project:
        return _deny(ctx, "get_sprint_issues", payload, "cross-project tool call blocked")

    try:
        rows = jira_client.get_sprint_issues(args.project_key, args.sprint_id, ctx.allowed_project)
    except JiraError as err:
        return _error(ctx, "get_sprint_issues", payload, err)

    records = _remember(ctx, rows)
    health = analyze_sprint(records, args.project_key, args.sprint_id, ctx.as_of)
    ctx.health = health
    keys = [r.issue_key for r in records]
    _trace(ctx, name="get_sprint_issues", args=payload, issue_keys=keys, http_status=200)
    return {
        "status": "ok",
        "issues": [r.model_dump() for r in records],
        "health": health.model_dump(mode="json"),
    }


def invoke_get_issue_details(ctx: JiraRunContext, issue_key: str) -> dict[str, Any]:
    raw_args = {"issue_key": issue_key}
    try:
        args = IssueDetailsArgs(issue_key=issue_key)
    except ValidationError as exc:
        _trace(ctx, name="get_issue_details", args=raw_args, blocked=True, error=str(exc), http_status=422)
        return {"status": "error", "reason": "malformed tool args", "detail": str(exc)}

    payload = args.model_dump()
    prefix = args.issue_key.split("-", 1)[0]
    if prefix != ctx.allowed_project:
        return _deny(ctx, "get_issue_details", payload, "cross-project tool call blocked")

    try:
        row = jira_client.get_issue_details(args.issue_key, ctx.allowed_project)
    except JiraError as err:
        return _error(ctx, "get_issue_details", payload, err)

    if str(row.get("project_id", "")).upper() != ctx.allowed_project:
        return _deny(ctx, "get_issue_details", payload, "cross-project issue blocked")

    records = _remember(ctx, [row])
    _trace(
        ctx,
        name="get_issue_details",
        args=payload,
        issue_keys=[records[0].issue_key],
        http_status=200,
    )
    return {"status": "ok", "issue": records[0].model_dump()}


@function_tool
def get_project_info(ctx: RunContextWrapper[JiraRunContext], project_key: str) -> dict[str, Any]:
    """Read project metadata for one Jira project. Read-only.

    Args:
        project_key: Project key ALPHA, BETA, or GAMMA.
    """
    return invoke_get_project_info(ctx.context, project_key)


@function_tool
def get_sprint_issues(
    ctx: RunContextWrapper[JiraRunContext],
    project_key: str,
    sprint_id: int,
) -> dict[str, Any]:
    """Read issues in one sprint and attach Python-computed overdue/blocker flags.

    Args:
        project_key: Project key ALPHA, BETA, or GAMMA.
        sprint_id: Numeric sprint id, typically 12 in the training fixture.
    """
    return invoke_get_sprint_issues(ctx.context, project_key, sprint_id)


@function_tool
def get_issue_details(ctx: RunContextWrapper[JiraRunContext], issue_key: str) -> dict[str, Any]:
    """Read one Jira issue by key. Read-only.

    Args:
        issue_key: Issue key such as ALPHA-103.
    """
    return invoke_get_issue_details(ctx.context, issue_key)


READ_TOOLS = [get_project_info, get_sprint_issues, get_issue_details]
READ_TOOL_NAMES = ("get_project_info", "get_sprint_issues", "get_issue_details")
