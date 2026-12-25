from fastapi.testclient import TestClient

from conftest import login


def test_health(client: TestClient):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_ready_reports_chunks(client: TestClient):
    res = client.get("/health/ready")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["chunks"] > 0
    assert body["jira"] is True


def test_login_and_me_scope(client: TestClient):
    headers = login(client, "pm-alpha")
    denied = client.post("/ask", json={"question": "What is the UAT sign-off date?"})
    assert denied.status_code == 401
    bad = client.post(
        "/auth/login",
        json={"username": "pm-alpha", "password": "wrong"},
    )
    assert bad.status_code == 401
    assert headers["Authorization"].startswith("Bearer ")


def test_invalid_bearer_is_401(client: TestClient):
    res = client.post(
        "/ask",
        headers={"Authorization": "Bearer not-a-real-token"},
        json={"question": "What is the UAT sign-off date?"},
    )
    assert res.status_code == 401


def test_cross_project_token_denied(client: TestClient):
    headers = login(client, "pm-alpha")
    res = client.post(
        "/analyze-sprint",
        headers=headers,
        json={"project_id": "BETA", "sprint_id": 12, "as_of": "2026-12-12"},
    )
    assert res.status_code == 403
