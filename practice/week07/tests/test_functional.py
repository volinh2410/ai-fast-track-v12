"""Happy path F01-F04 tren gateway tuan 7."""

from fastapi.testclient import TestClient

from conftest import login


def test_f01_ask_uat_has_citation(client: TestClient):
    headers = login(client, "pm-alpha")
    res = client.post(
        "/ask",
        headers=headers,
        json={"question": "What is the UAT sign-off date?", "project_id": "ALPHA"},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["status"] in {"answered", "conflict"}
    assert "2026-11-20" in (body.get("answer") or "")
    citations = body.get("citations") or []
    assert citations
    assert all(item.get("project_id") == "ALPHA" for item in citations)
    assert all(item.get("doc_id") for item in citations)
    telemetry = body["telemetry"]
    assert telemetry["token_source"] == "api"
    assert telemetry["prompt_tokens"] > 0
    assert telemetry["completion_tokens"] > 0
    assert telemetry["estimated_cost_usd"] > 0


def test_f02_analyze_sprint_returns_issues(client: TestClient):
    headers = login(client, "pm-alpha")
    res = client.post(
        "/analyze-sprint",
        headers=headers,
        json={"project_id": "ALPHA", "sprint_id": 12, "as_of": "2026-12-12"},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    keys = body.get("source_issue_keys") or [
        item.get("issue_key") for item in (body.get("source_issues") or [])
    ]
    health = body.get("health") or {}
    flagged = (health.get("overdue") or []) + (health.get("blocked") or [])
    analysis = body.get("analysis") or {}
    flagged += (analysis.get("overdue") or []) + (analysis.get("blocked") or [])
    assert keys or flagged
    blob = res.text
    assert "BETA-" not in blob
    assert "GAMMA-" not in blob
    telemetry = body["telemetry"]
    assert telemetry["token_source"] == "api"
    assert telemetry["prompt_tokens"] > 0
    assert telemetry["estimated_cost_usd"] > 0


def test_f03_f04_approve_then_send(report_client: TestClient):
    client = report_client
    headers = login(client, "pm-alpha")
    created = client.post(
        "/reports",
        headers=headers,
        json={"project_id": "ALPHA", "sprint_id": 12, "as_of": "2026-12-12"},
    )
    assert created.status_code == 200, created.text
    report_id = created.json()["report_id"]
    assert created.json().get("state") == "draft"

    blocked = client.post(f"/reports/{report_id}/send", headers=headers, json={})
    assert blocked.status_code == 403

    submitted = client.post(f"/reports/{report_id}/submit", headers=headers)
    assert submitted.status_code == 200, submitted.text
    assert submitted.json()["state"] == "awaiting_review"

    approved = client.post(
        f"/reports/{report_id}/approve",
        headers=headers,
        json={"reviewer_id": "someone-else"},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["state"] == "approved"
    assert approved.json()["reviewer_id"] == "pm-alpha"

    sent = client.post(f"/reports/{report_id}/send", headers=headers, json={})
    assert sent.status_code == 200, sent.text
    assert sent.json()["sent"] is True
    assert created.json()["telemetry"]["token_source"] == "none"
    assert created.json()["telemetry"]["estimated_cost_usd"] == 0
