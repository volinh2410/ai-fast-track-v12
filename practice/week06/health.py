"""Tinh overdue / blocker bang Python. Model khong tu gan co."""

from __future__ import annotations

from datetime import date

from schemas import IssueRecord, SprintHealth


def is_blocked(issue: IssueRecord) -> bool:
    return issue.status == "Blocked" or bool(issue.blocker)


def is_overdue(issue: IssueRecord, as_of: date) -> bool:
    if issue.status == "Done":
        return False
    return date.fromisoformat(issue.due_date) < as_of


def analyze_sprint(
    issues: list[IssueRecord],
    project_id: str,
    sprint_id: int,
    as_of: date,
) -> SprintHealth:
    return SprintHealth(
        project_id=project_id,
        sprint_id=sprint_id,
        as_of=as_of,
        issue_count=len(issues),
        done_keys=[i.issue_key for i in issues if i.status == "Done"],
        overdue_keys=[i.issue_key for i in issues if is_overdue(i, as_of)],
        blocked_keys=[i.issue_key for i in issues if is_blocked(i)],
        source_issue_keys=[i.issue_key for i in issues],
    )


def issue_passage(issue: IssueRecord, as_of: date) -> str:
    bits = [
        f"{issue.issue_key} status={issue.status}",
        f"assignee={issue.assignee}",
        f"due_date={issue.due_date}",
        f"priority={issue.priority}",
        f"summary={issue.summary}",
    ]
    if issue.blocker:
        bits.append(f"blocker={issue.blocker}")
    if is_overdue(issue, as_of):
        bits.append(f"overdue_as_of={as_of.isoformat()}")
    return "; ".join(bits)
