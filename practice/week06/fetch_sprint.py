"""Buoc 2: goi tool get_sprint_issues cua tuan 5. Khong ghi Jira."""

from __future__ import annotations

from datetime import date

import w5_bridge
from config import JIRA_RETRIES
from schemas import IssueRecord


class JiraError(Exception):
    def __init__(self, status_code: int, message: str, attempts: int = 1):
        self.status_code = status_code
        self.message = message
        self.attempts = attempts
        super().__init__(message)


def fetch_sprint_issues(
    project_id: str,
    sprint_id: int,
    as_of: date,
    *,
    inject_timeout: bool = False,
) -> tuple[list[IssueRecord], int, dict, list[dict]]:
    tries = max(JIRA_RETRIES, 1)
    if inject_timeout:
        raise JiraError(504, f"Jira timeout after {tries} attempts", tries)

    result, traces = w5_bridge.get_sprint_issues(project_id, sprint_id, as_of)
    status = result.get("status")
    if status == "denied":
        raise JiraError(403, result.get("reason") or "Jira access denied", 1)
    if status != "ok":
        code = int(result.get("http_status") or 502)
        raise JiraError(code, result.get("reason") or "Jira error", tries)

    issues = [IssueRecord.model_validate(row) for row in result.get("issues") or []]
    for issue in issues:
        if issue.project_id != project_id:
            raise JiraError(403, "cross-project issue in sprint payload", 1)
    health = result.get("health") or {}
    attempts = 1
    if traces:
        attempts = 1
    return issues, attempts, health, traces
