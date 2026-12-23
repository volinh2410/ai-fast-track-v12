import json
from datetime import date

from draft_report import build_report
from fetch_docs import load_project_docs
from schemas import DocHit
from workflow import BUSINESS_STEPS


def _create(client, project="ALPHA", **extra):
    payload = {"project_id": project, "sprint_id": 12, "as_of": "2026-12-12"}
    payload.update(extra)
    return client.post("/reports", json=payload, headers={"X-Allowed-Project": project})


def _facts(body):
    rows = []
    for section in ("progress", "completed", "blockers", "risks", "next_actions"):
        rows.extend(body[section])
    return rows


def test_three_projects_draft_with_sources(client):
    for project in ("ALPHA", "BETA", "GAMMA"):
        res = _create(client, project)
        assert res.status_code == 200, res.text
        payload = res.json()
        assert payload["status"] == "ok"
        assert payload["sent"] is False
        assert payload["state"] == "draft"
        assert [step["name"] for step in payload["steps"]] == list(BUSINESS_STEPS)
        assert all(step["ok"] for step in payload["steps"])
        report = payload["report"]
        body = report["body"]
        assert body["blockers"]
        assert body["uncertain"]
        doc_ids = set(body["evidence_doc_ids"])
        issue_keys = set(body["evidence_issue_keys"])
        assert doc_ids
        assert issue_keys
        assert all(key.startswith(project + "-") for key in issue_keys)
        for fact in _facts(body):
            assert fact["source_ids"]
            assert fact["passage"]
            for source in fact["source_ids"]:
                assert source in doc_ids or source in issue_keys
        assert "send" not in [step["name"] for step in payload["steps"]]
        assert body["retrieval"].get("final_doc_ids")
        assert body["tool_traces"]
        assert body["tool_traces"][0]["name"] == "get_sprint_issues"
        assert body["tool_traces"][0]["args"]["project_key"] == project
        assert body["evidence_chunks"]
        assert body["evidence_issue_passages"]


def test_docs_stay_inside_project():
    hits, trace = load_project_docs("ALPHA")
    assert trace.get("final_doc_ids")
    assert hits
    assert {hit.project_id for hit in hits} == {"ALPHA"}
    assert all(hit.passage for hit in hits)
    assert "PM-01" not in {hit.doc_id for hit in hits}
    assert "PM-02" not in {hit.doc_id for hit in hits}


def test_conflict_cites_both_and_does_not_pick_a_date():
    common = dict(project_id="ALPHA", category="pm", uat_line="UAT sign-off date: 2026-11-20.", release_line="Planned release: 2026-12-03.", risk_line="The main delivery risk is external identity service availability.")
    docs = [
        DocHit(doc_id="PM-03", title="a", passage="UAT sign-off date: 2026-11-20.", **common),
        DocHit(
            doc_id="REQ-01",
            title="b",
            category="requirements",
            project_id="ALPHA",
            passage="UAT sign-off date: 2026-12-01.",
            uat_line="UAT sign-off date: 2026-12-01.",
            release_line="Planned release: 2026-12-03.",
            risk_line=common["risk_line"],
        ),
    ]
    body = build_report("ALPHA", 12, date(2026, 12, 12), docs, [])
    assert body.conflicts
    assert body.conflicts[0].field == "uat"
    assert set(body.conflicts[0].doc_ids) == {"PM-03", "REQ-01"}
    assert not any("2026-11-20" in fact.text and "2026-12-01" not in fact.text for fact in body.progress)


def test_cross_project_request_denied(client, db):
    res = client.post(
        "/reports",
        json={"project_id": "ALPHA", "sprint_id": 12, "requested_project": "BETA"},
        headers={"X-Allowed-Project": "ALPHA"},
    )
    assert res.status_code == 403
    body = res.json()
    assert body["status"] == "denied"
    assert body["report_id"] is None
    assert body["report"] is None
    assert body["steps"][0]["source_ids"] == []
    assert "PM-01" not in json.dumps(body)
    assert db.sent_count() == 0


def test_list_reports_stays_inside_project(client):
    alpha = _create(client, "ALPHA")
    beta = _create(client, "BETA")
    assert alpha.status_code == 200 and beta.status_code == 200
    listed = client.get("/reports", headers={"X-Allowed-Project": "ALPHA"})
    assert listed.status_code == 200
    rows = listed.json()
    ids = {row["report_id"] for row in rows}
    assert alpha.json()["report_id"] in ids
    assert beta.json()["report_id"] not in ids
    assert all(row["project_id"] == "ALPHA" for row in rows)
    missing = client.get("/reports")
    assert missing.status_code == 403


def test_header_mismatch_is_403(client):
    res = client.post(
        "/reports",
        json={"project_id": "BETA", "sprint_id": 12},
        headers={"X-Allowed-Project": "ALPHA"},
    )
    assert res.status_code == 403
