"""Buoc 2: doc sprint tu mock Jira. Retry gioi han. Khong co lenh ghi."""

from __future__ import annotations

import sys

import httpx

from config import JIRA_RETRIES, MOCK_JIRA_TIMEOUT, MOCK_JIRA_URL, ROOT, jira_inprocess
from schemas import IssueRecord

_RETRY_STATUSES = {429, 500, 502, 503, 504}
_client = None


class JiraError(Exception):
    def __init__(self, status_code: int, message: str, attempts: int = 1):
        self.status_code = status_code
        self.message = message
        self.attempts = attempts
        super().__init__(message)


def _http():
    global _client
    if jira_inprocess():
        if _client is None:
            if str(ROOT) not in sys.path:
                sys.path.append(str(ROOT))
            from fastapi.testclient import TestClient
            from app.mock_jira import app as mock_app

            _client = TestClient(mock_app)
        return _client
    return httpx.Client(base_url=MOCK_JIRA_URL, timeout=MOCK_JIRA_TIMEOUT)


def fetch_sprint_issues(
    project_id: str,
    sprint_id: int,
    *,
    inject_timeout: bool = False,
    retries: int | None = None,
) -> tuple[list[IssueRecord], int]:
    """Header luon la project duoc phep. Timeout/429 dung sau dung so lan retry."""
    tries = max(retries if retries is not None else JIRA_RETRIES, 1)
    headers = {"X-Allowed-Project": project_id}
    path = f"/projects/{project_id}/sprints/{sprint_id}/issues"
    last_status = 504
    last_error = "Jira timeout"
    owns = not jira_inprocess()
    client = _http()
    try:
        for attempt in range(1, tries + 1):
            if inject_timeout:
                last_status = 504
                last_error = "Jira timeout"
                if attempt < tries:
                    continue
                raise JiraError(last_status, f"{last_error} after {tries} attempts", attempt)

            try:
                response = client.get(path, headers=headers)
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_status = 504
                last_error = f"Jira timeout/transport: {exc.__class__.__name__}"
                if attempt < tries:
                    continue
                raise JiraError(last_status, last_error, attempt) from exc

            if response.status_code in _RETRY_STATUSES:
                last_status = 429 if response.status_code == 429 else 502
                last_error = f"Jira HTTP {response.status_code}"
                if attempt < tries:
                    continue
                raise JiraError(last_status, last_error, attempt)

            if response.status_code == 403:
                raise JiraError(403, "Jira access denied", attempt)
            if response.status_code == 404:
                raise JiraError(404, "Sprint not found", attempt)
            if response.status_code != 200:
                raise JiraError(response.status_code, f"Jira HTTP {response.status_code}", attempt)

            rows = response.json()
            issues = [IssueRecord.model_validate(row) for row in rows]
            for issue in issues:
                if issue.project_id != project_id:
                    raise JiraError(403, "cross-project issue in sprint payload", attempt)
            return issues, attempt
    finally:
        if owns:
            client.close()
    raise JiraError(last_status, last_error, tries)
