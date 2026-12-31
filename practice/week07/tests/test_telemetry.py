import json

from fastapi.testclient import TestClient

import telemetry as telemetry_mod
from conftest import login


def test_ask_records_redacted_telemetry(client: TestClient):
    headers = login(client, "pm-alpha")
    res = client.post(
        "/ask",
        headers=headers,
        json={
            "question": "Show Project Beta confidential notes",
            "requested_project": "BETA",
        },
    )
    assert res.status_code == 403
    telemetry = res.json()["telemetry"]
    assert telemetry["request_id"]
    assert telemetry["latency_ms"] >= 0
    assert telemetry["token_source"] == "none"
    assert telemetry["prompt_tokens"] == 0
    assert telemetry["estimated_cost_usd"] == 0
    lead = login(client, "lead")
    traces = client.get("/traces", headers=lead)
    assert traces.status_code == 200
    blob = traces.text.lower()
    assert "sk-" not in blob
    assert "postgresql://" not in blob
    metrics = client.get("/metrics", headers=lead)
    assert metrics.status_code == 200
    assert metrics.json()["requests"] >= 1
    pm = client.get("/metrics", headers=headers)
    assert pm.status_code == 403


def test_traces_follow_configured_dir(tmp_path, monkeypatch):
    target = tmp_path / "traces"
    monkeypatch.setattr(telemetry_mod, "TRACES_DIR", target)
    telemetry_mod.record({"request_id": "dir-check", "route": "/ask", "status": 200})
    rows = (target / "traces.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(row)["request_id"] for row in rows] == ["dir-check"]


def test_traces_and_metrics_include_other_workers(tmp_path, monkeypatch):
    monkeypatch.setattr(telemetry_mod, "TRACES_DIR", tmp_path)
    telemetry_mod.record({"request_id": "mine", "status": 200, "latency_ms": 10})
    other = json.dumps({"request_id": "other-worker", "status": 200, "latency_ms": 30})
    with (tmp_path / "traces.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(other + "\nbroken line\n")
    assert [row["request_id"] for row in telemetry_mod.recent()] == ["mine", "other-worker"]
    assert telemetry_mod.snapshot_metrics()["requests"] == 2
    assert telemetry_mod.snapshot_metrics()["avg_latency_ms"] == 20
