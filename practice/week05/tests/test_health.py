from datetime import date

from health import analyze_sprint, is_blocked, is_overdue
from schemas import IssueRecord


def _issue(**kwargs) -> IssueRecord:
    base = dict(
        issue_key="ALPHA-102",
        project_id="ALPHA",
        sprint_id=12,
        status="In Progress",
        summary="task",
        assignee="Binh",
        due_date="2026-11-17",
        blocker=None,
        issue_type="Story",
        priority="P2",
    )
    base.update(kwargs)
    return IssueRecord(**base)


def test_done_issue_is_not_overdue():
    issue = _issue(status="Done", due_date="2026-11-17")
    assert is_overdue(issue, date(2026, 12, 12)) is False


def test_open_past_due_is_overdue():
    issue = _issue(status="In Progress", due_date="2026-11-17")
    assert is_overdue(issue, date(2026, 12, 12)) is True


def test_blocked_from_status_or_blocker_text():
    assert is_blocked(_issue(status="Blocked", blocker="Awaiting API contract"))
    assert is_blocked(_issue(status="In Progress", blocker="waiting"))
    assert not is_blocked(_issue(status="In Progress", blocker=None))


def test_sprint_health_flags_alpha_fixture_pattern():
    issues = [
        _issue(issue_key="ALPHA-101", status="Done", due_date="2026-12-02", assignee="Anh"),
        _issue(issue_key="ALPHA-102", status="In Progress", due_date="2026-11-17"),
        _issue(
            issue_key="ALPHA-103",
            status="Blocked",
            due_date="2026-11-17",
            blocker="Awaiting API contract",
            assignee="Chi",
            priority="P1",
        ),
        _issue(issue_key="ALPHA-104", status="To Do", due_date="2026-12-02", assignee="Duy"),
    ]
    health = analyze_sprint(issues, "ALPHA", 12, date(2026, 12, 12))
    overdue_keys = [i.issue_key for i in health.overdue]
    blocked_keys = [i.issue_key for i in health.blocked]
    assert overdue_keys == ["ALPHA-102", "ALPHA-103", "ALPHA-104"]
    assert blocked_keys == ["ALPHA-103"]
    assert health.blocked[0].assignee == "Chi"
    assert "Awaiting API contract" in health.blocked[0].evidence
