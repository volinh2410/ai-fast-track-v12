"""Tinh overdue / blocker bang Python tu record Jira. Model khong tu gan co."""

from __future__ import annotations

from datetime import date

from schemas import FlaggedIssue, IssueRecord, SprintHealth


def parse_due(value: str) -> date:
    return date.fromisoformat(value)


def is_blocked(issue: IssueRecord) -> bool:
    return issue.status == "Blocked" or bool(issue.blocker)


def is_overdue(issue: IssueRecord, as_of: date) -> bool:
    if issue.status == "Done":
        return False
    return parse_due(issue.due_date) < as_of


def flag_issue(issue: IssueRecord, as_of: date) -> FlaggedIssue:
    overdue = is_overdue(issue, as_of)
    blocked = is_blocked(issue)
    bits = [
        f"{issue.issue_key} status={issue.status}",
        f"assignee={issue.assignee}",
        f"due_date={issue.due_date}",
        f"priority={issue.priority}",
    ]
    if issue.blocker:
        bits.append(f"blocker={issue.blocker}")
    if overdue:
        bits.append(f"overdue_as_of={as_of.isoformat()}")
    return FlaggedIssue(
        issue_key=issue.issue_key,
        status=issue.status,
        assignee=issue.assignee,
        due_date=issue.due_date,
        priority=issue.priority,
        summary=issue.summary,
        blocker=issue.blocker,
        overdue=overdue,
        blocked=blocked,
        evidence="; ".join(bits),
    )


def analyze_sprint(
    issues: list[IssueRecord],
    project_id: str,
    sprint_id: int,
    as_of: date,
) -> SprintHealth:
    flagged = [flag_issue(i, as_of) for i in issues]
    return SprintHealth(
        project_id=project_id,
        sprint_id=sprint_id,
        as_of=as_of,
        issue_count=len(issues),
        overdue=[f for f in flagged if f.overdue],
        blocked=[f for f in flagged if f.blocked],
        source_issue_keys=[i.issue_key for i in issues],
    )
