def _post(client, inject):
    return client.post(
        "/reports",
        json={"project_id": "ALPHA", "sprint_id": 12, "as_of": "2026-12-12"},
        headers={"X-Allowed-Project": "ALPHA", "X-W6-Inject": inject},
    )


def test_jira_timeout_stops_safely(client, db):
    res = _post(client, "jira_timeout")
    assert res.status_code == 503
    body = res.json()
    assert body["status"] == "failed"
    assert body["sent"] is False
    assert body["report_id"] is None
    sprint = next(step for step in body["steps"] if step["name"] == "fetch_sprint")
    assert sprint["ok"] is False
    assert sprint["attempts"] == 3
    assert "timeout" in sprint["detail"].lower()
    assert db.sent_count() == 0


def test_docs_failure_stops_before_draft(client, db):
    res = _post(client, "docs_failure")
    assert res.status_code == 503
    body = res.json()
    assert body["report_id"] is None
    assert body["sent"] is False
    assert [step["name"] for step in body["steps"]] == ["fetch_docs"]
    assert body["steps"][0]["ok"] is False
    assert db.sent_count() == 0


def test_partial_draft_is_not_stored(client, db):
    res = _post(client, "partial_draft")
    assert res.status_code == 503
    body = res.json()
    assert body["report_id"] is None
    assert body["sent"] is False
    names = [step["name"] for step in body["steps"]]
    assert names == ["fetch_docs", "fetch_sprint", "draft_report"]
    assert body["steps"][0]["ok"] is True
    assert body["steps"][1]["ok"] is True
    assert body["steps"][2]["ok"] is False
    assert db.sent_count() == 0


def test_use_docs_false_skips_retrieval(client, db, monkeypatch):
    import workflow

    def boom_docs(project_id):
        raise AssertionError("load_project_docs must not run when use_docs is false")

    def boom_jira(*args, **kwargs):
        raise AssertionError("fetch_sprint_issues must not run when docs are turned off")

    monkeypatch.setattr(workflow, "load_project_docs", boom_docs)
    monkeypatch.setattr(workflow, "fetch_sprint_issues", boom_jira)
    res = client.post(
        "/reports",
        json={"project_id": "ALPHA", "sprint_id": 12, "as_of": "2026-12-12", "use_docs": False},
        headers={"X-Allowed-Project": "ALPHA"},
    )
    assert res.status_code == 503
    body = res.json()
    assert body["status"] == "failed"
    assert body["report_id"] is None
    assert body["sent"] is False
    assert [step["name"] for step in body["steps"]] == ["fetch_docs"]
    assert body["steps"][0]["ok"] is False
    assert "turned off" in body["steps"][0]["detail"]
    assert db.sent_count() == 0


def test_use_jira_false_skips_sprint_tool(client, db, monkeypatch):
    import workflow

    called = {"docs": 0}

    real_docs = workflow.load_project_docs

    def docs(project_id):
        called["docs"] += 1
        return real_docs(project_id)

    def boom_jira(*args, **kwargs):
        raise AssertionError("fetch_sprint_issues must not run when use_jira is false")

    monkeypatch.setattr(workflow, "load_project_docs", docs)
    monkeypatch.setattr(workflow, "fetch_sprint_issues", boom_jira)
    res = client.post(
        "/reports",
        json={"project_id": "ALPHA", "sprint_id": 12, "as_of": "2026-12-12", "use_jira": False},
        headers={"X-Allowed-Project": "ALPHA"},
    )
    assert res.status_code == 503
    body = res.json()
    assert body["status"] == "failed"
    assert body["report_id"] is None
    assert body["sent"] is False
    assert called["docs"] == 1
    assert [step["name"] for step in body["steps"]] == ["fetch_docs", "fetch_sprint"]
    assert body["steps"][0]["ok"] is True
    assert body["steps"][1]["ok"] is False
    assert "turned off" in body["steps"][1]["detail"]
    assert db.sent_count() == 0


def test_inject_in_body_is_ignored(client):
    res = client.post(
        "/reports",
        json={
            "project_id": "ALPHA",
            "sprint_id": 12,
            "as_of": "2026-12-12",
            "inject": "jira_timeout",
        },
        headers={"X-Allowed-Project": "ALPHA"},
    )
    assert res.status_code == 200
    assert res.json()["state"] == "draft"
