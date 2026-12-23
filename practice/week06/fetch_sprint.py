"""Buoc 2: goi tool get_sprint_issues cua tuan 5. Timeout di qua retry cua client."""

from __future__ import annotations

from datetime import date

import w5_bridge
from schemas import IssueRecord


class JiraError(Exception):
    def __init__(self, status_code: int, message: str, attempts: int = 1, traces: list[dict] | None = None):
        self.status_code = status_code
        self.message = message
        self.attempts = attempts
        self.traces = traces or []
        super().__init__(message)


def fetch_sprint_issues(
    project_id: str,
    sprint_id: int,
    as_of: date,
    *,
    inject_timeout: bool = False,
) -> tuple[list[IssueRecord], int, dict, list[dict]]:
    result, traces, attempts = w5_bridge.get_sprint_issues(
        project_id,
        sprint_id,
        as_of,
        force_timeout=inject_timeout,
    )
    status = result.get("status")
    if status == "denied":
        raise JiraError(403, result.get("reason") or "Jira access denied", attempts, traces)
    if status != "ok":
        code = int(result.get("http_status") or 502)
        raise JiraError(code, result.get("reason") or "Jira error", attempts, traces)

    issues = [IssueRecord.model_validate(row) for row in result.get("issues") or []]
    for issue in issues:
        if issue.project_id != project_id:
            raise JiraError(403, "cross-project issue in sprint payload", attempts, traces)
    health = result.get("health") or {}
    return issues, attempts, health, traces
