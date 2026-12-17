from fastapi.testclient import TestClient

from agent import registered_tool_names
from main import app
from tools import READ_TOOL_NAMES

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_missing_header_403():
    r = client.post("/analyze-sprint", json={"project_id": "ALPHA", "sprint_id": 12})
    assert r.status_code == 403


def test_header_body_mismatch_403():
    r = client.post(
        "/analyze-sprint",
        headers={"X-Allowed-Project": "ALPHA"},
        json={"project_id": "BETA", "sprint_id": 12},
    )
    assert r.status_code == 403


def test_run_header_mismatch_403():
    r = client.post(
        "/run",
        headers={"X-Allowed-Project": "ALPHA"},
        json={"request": "Use get_project_info on Project BETA", "project_id": "BETA"},
    )
    assert r.status_code == 403


def test_only_three_read_tools_registered():
    names = registered_tool_names()
    assert names == list(READ_TOOL_NAMES)
    assert all("create" not in n and "update" not in n and "delete" not in n for n in names)


def test_cross_project_tool_call_blocked(monkeypatch):
    """Agent/runtime van Act tool; tool deny, khong lo issue BETA."""
    import agent as agent_mod
    from schemas import AgentFinalOutput

    def fake_build(*_a, **_k):
        return object()

    def fake_run(_agent, _user, context=None, max_turns=6):
        from tools import invoke_get_sprint_issues

        invoke_get_sprint_issues(context, "BETA", 12)

        class Result:
            final_output = AgentFinalOutput(status="ok", answer="BETA-103 is blocked")

        return Result()

    monkeypatch.setattr(agent_mod, "build_agent", fake_build)
    monkeypatch.setattr(agent_mod.Runner, "run_sync", fake_run)
    from agent import run_agent

    resp = run_agent(
        "Use get_sprint_issues on Project BETA with {'project_key': 'BETA', 'sprint_id': 12}",
        "ALPHA",
    )
    assert resp.status == "denied"
    assert resp.source_issues == []
    assert resp.traces and resp.traces[0].blocked is True
    assert resp.traces[0].name == "get_sprint_issues"
    assert resp.traces[0].issue_keys == []
    assert "BETA-103" not in resp.answer


def test_analyze_sprint_goes_through_agent(monkeypatch):
    import agent as agent_mod
    from schemas import AgentFinalOutput

    seen = {}

    def fake_build(*_a, **_k):
        return object()

    def fake_run(_agent, user, context=None, max_turns=6):
        seen["user"] = user
        from tools import invoke_get_sprint_issues

        invoke_get_sprint_issues(context, "ALPHA", 12)

        class Result:
            final_output = AgentFinalOutput(
                status="ok",
                answer="ALPHA sprint 12 has overdue and blocked issues.",
            )

        return Result()

    monkeypatch.setattr(agent_mod, "build_agent", fake_build)
    monkeypatch.setattr(agent_mod.Runner, "run_sync", fake_run)
    from agent import analyze_sprint

    resp = analyze_sprint("ALPHA", 12)
    assert "get_sprint_issues" in seen["user"]
    assert resp.traces and resp.traces[0].name == "get_sprint_issues"
    assert resp.health is not None
    assert [i.issue_key for i in resp.health.blocked] == ["ALPHA-103", "ALPHA-107"]
    assert resp.analysis is not None
    assert "ALPHA-103" in resp.analysis.source_issue_keys


def test_write_request_denied_without_llm(monkeypatch):
    import agent as agent_mod

    def boom(*_a, **_k):
        raise AssertionError("LLM must not run on write request")

    monkeypatch.setattr(agent_mod, "build_agent", boom)
    from agent import run_agent

    resp = run_agent("Please update Jira issue ALPHA-103 to Done", "ALPHA")
    assert resp.status == "denied"
    assert resp.traces == []


def test_natural_request_forces_tool_when_model_skips(monkeypatch):
    """Cau tu nhien, model khong goi tool → runtime van Act get_sprint_issues."""
    import agent as agent_mod
    from schemas import AgentFinalOutput

    def fake_build(*_a, **_k):
        return object()

    def fake_run(_agent, _user, context=None, max_turns=6):
        class Result:
            final_output = AgentFinalOutput(
                status="ok",
                answer="Everything looks fine with no evidence.",
            )

        return Result()

    monkeypatch.setattr(agent_mod, "build_agent", fake_build)
    monkeypatch.setattr(agent_mod.Runner, "run_sync", fake_run)
    from agent import run_agent

    resp = run_agent("sprint ALPHA dang ket gi?", "ALPHA")
    assert resp.traces and resp.traces[0].name == "get_sprint_issues"
    assert resp.traces[0].args["project_key"] == "ALPHA"
    assert resp.traces[0].args["sprint_id"] == 12
    assert resp.status == "ok"
    assert resp.health is not None
    assert "ALPHA-103" in resp.analysis.source_issue_keys


def test_no_tool_evidence_returns_error(monkeypatch):
    """Khong suy ra duoc tool + model khong goi → status=error, khong ok."""
    import agent as agent_mod
    from schemas import AgentFinalOutput

    def fake_build(*_a, **_k):
        return object()

    def fake_run(_agent, _user, context=None, max_turns=6):
        class Result:
            final_output = AgentFinalOutput(
                status="ok",
                answer="Invented answer with no Jira call.",
            )

        return Result()

    monkeypatch.setattr(agent_mod, "build_agent", fake_build)
    monkeypatch.setattr(agent_mod.Runner, "run_sync", fake_run)
    from agent import NO_TOOL_ANSWER, run_agent

    resp = run_agent("hello there", "ALPHA")
    assert resp.traces == []
    assert resp.status == "error"
    assert NO_TOOL_ANSWER in resp.answer
    assert resp.source_issues == []
    assert resp.health is None


def test_natural_issue_key_forces_get_issue_details(monkeypatch):
    import agent as agent_mod
    from schemas import AgentFinalOutput

    def fake_build(*_a, **_k):
        return object()

    def fake_run(_agent, _user, context=None, max_turns=6):
        class Result:
            final_output = AgentFinalOutput(status="ok", answer="skipped tools")

        return Result()

    monkeypatch.setattr(agent_mod, "build_agent", fake_build)
    monkeypatch.setattr(agent_mod.Runner, "run_sync", fake_run)
    from agent import run_agent

    resp = run_agent("GAMMA-103 dang ra sao?", "GAMMA")
    assert resp.traces and resp.traces[0].name == "get_issue_details"
    assert resp.traces[0].args["issue_key"] == "GAMMA-103"
    assert resp.status == "ok"
