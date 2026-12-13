"""HTTP client toi mock Jira. Retry gioi han; khong bao gio POST/PUT/PATCH."""

from __future__ import annotations

import sys
import time
from typing import Any

import httpx

from config import (
    JIRA_INPROCESS,
    MOCK_JIRA_RETRIES,
    MOCK_JIRA_TIMEOUT,
    MOCK_JIRA_URL,
    ROOT,
)

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class JiraError(Exception):
    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        self.message = message
        super().__init__(message)


_RETRY_STATUSES = {429, 500, 502, 503, 504}
_inprocess_client = None


def _client() -> httpx.Client:
    global _inprocess_client
    if JIRA_INPROCESS:
        if _inprocess_client is None:
            from fastapi.testclient import TestClient
            from app.mock_jira import app as mock_app

            _inprocess_client = TestClient(mock_app)
        return _inprocess_client  # type: ignore[return-value]
    return httpx.Client(base_url=MOCK_JIRA_URL, timeout=MOCK_JIRA_TIMEOUT)


def _sleep(attempt: int, retry_after: str | None) -> None:
    if retry_after:
        try:
            time.sleep(min(float(retry_after), 4.0))
            return
        except ValueError:
            pass
    time.sleep(min(0.2 * (2**attempt), 2.0))


def request_json(path: str, allowed_project: str) -> Any:
    """GET read-only. Header luon la project duoc phep, khong phai project user xin."""
    headers = {"X-Allowed-Project": allowed_project}
    last_error = "Jira unavailable"
    last_status = 503
    owns_client = not JIRA_INPROCESS
    client = _client()
    try:
        for attempt in range(max(MOCK_JIRA_RETRIES, 1)):
            try:
                response = client.get(path, headers=headers)
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_status = 504
                last_error = f"Jira timeout/transport: {exc.__class__.__name__}"
                if attempt + 1 < MOCK_JIRA_RETRIES:
                    _sleep(attempt, None)
                    continue
                raise JiraError(504, last_error) from exc

            if response.status_code in _RETRY_STATUSES:
                last_status = 429 if response.status_code == 429 else 502
                last_error = f"Jira HTTP {response.status_code}"
                if attempt + 1 < MOCK_JIRA_RETRIES:
                    _sleep(attempt, response.headers.get("Retry-After"))
                    continue
                raise JiraError(last_status, last_error)

            if response.status_code == 403:
                raise JiraError(403, "Training access denied")
            if response.status_code == 404:
                raise JiraError(404, "Jira record not found")
            if response.status_code >= 400:
                raise JiraError(response.status_code, f"Jira HTTP {response.status_code}")
            return response.json()
        raise JiraError(last_status, last_error)
    finally:
        if owns_client:
            client.close()


def get_project_info(project_key: str, allowed_project: str) -> dict[str, Any]:
    data = request_json(f"/projects/{project_key}", allowed_project)
    if not isinstance(data, dict):
        raise JiraError(502, "Malformed project payload")
    return data


def get_sprint_issues(project_key: str, sprint_id: int, allowed_project: str) -> list[dict[str, Any]]:
    data = request_json(
        f"/projects/{project_key}/sprints/{sprint_id}/issues",
        allowed_project,
    )
    if not isinstance(data, list):
        raise JiraError(502, "Malformed sprint payload")
    return data


def get_issue_details(issue_key: str, allowed_project: str) -> dict[str, Any]:
    data = request_json(f"/issues/{issue_key}", allowed_project)
    if not isinstance(data, dict):
        raise JiraError(502, "Malformed issue payload")
    return data
