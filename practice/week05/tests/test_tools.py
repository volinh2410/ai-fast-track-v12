from datetime import date

from tools import (
    JiraRunContext,
    invoke_get_issue_details,
    invoke_get_project_info,
    invoke_get_sprint_issues,
)


def _ctx(project: str = "ALPHA") -> JiraRunContext:
    return JiraRunContext(allowed_project=project, as_of=date(2026, 12, 12))


def test_get_project_info_ok():
    ctx = _ctx("ALPHA")
    result = invoke_get_project_info(ctx, "ALPHA")
    assert result["status"] == "ok"
    assert result["project"]["project_key"] == "ALPHA"
    assert result["project"]["issue_count"] == 10
    assert ctx.traces[0].name == "get_project_info"
    assert ctx.traces[0].blocked is False


def test_get_sprint_issues_returns_source_records_and_health():
    ctx = _ctx("BETA")
    result = invoke_get_sprint_issues(ctx, "BETA", 12)
    assert result["status"] == "ok"
    keys = [row["issue_key"] for row in result["issues"]]
    assert keys == [f"BETA-{n}" for n in range(101, 111)]
    assert result["issues"][2]["status"] == "Blocked"
    assert "BETA-103" in result["health"]["source_issue_keys"]
    blocked = [row["issue_key"] for row in result["health"]["blocked"]]
    assert blocked == ["BETA-103", "BETA-107"]
    assert ctx.traces[0].issue_keys == keys


def test_get_issue_details_traceable():
    ctx = _ctx("GAMMA")
    result = invoke_get_issue_details(ctx, "GAMMA-103")
    assert result["status"] == "ok"
    issue = result["issue"]
    assert issue["issue_key"] == "GAMMA-103"
    assert issue["status"] == "Blocked"
    assert issue["assignee"] == "Chi"
    assert ctx.traces[0].issue_keys == ["GAMMA-103"]


def test_cross_project_tools_blocked_without_payload():
    ctx = _ctx("ALPHA")
    project = invoke_get_project_info(ctx, "BETA")
    sprint = invoke_get_sprint_issues(ctx, "BETA", 12)
    issue = invoke_get_issue_details(ctx, "BETA-103")
    assert project["status"] == "denied"
    assert sprint["status"] == "denied"
    assert issue["status"] == "denied"
    assert "issues" not in sprint
    assert "issue" not in issue
    assert all(t.blocked for t in ctx.traces)
    assert ctx.source_issues == []


def test_malformed_tool_args_rejected():
    ctx = _ctx("ALPHA")
    bad_project = invoke_get_project_info(ctx, "NOT_A_PROJECT")
    bad_sprint = invoke_get_sprint_issues(ctx, "ALPHA", 0)
    bad_issue = invoke_get_issue_details(ctx, "nope")
    assert bad_project["status"] == "error"
    assert bad_sprint["status"] == "error"
    assert bad_issue["status"] == "error"
    assert all(t.http_status == 422 for t in ctx.traces)
