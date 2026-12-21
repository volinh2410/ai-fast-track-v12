"""Buoc 3: lap bao cao tu evidence. Moi fact gan nguon. Khong doan fact thieu."""

from __future__ import annotations

from datetime import date

from health import analyze_sprint, is_overdue, issue_passage
from schemas import ConflictNote, DocHit, IssueRecord, ReportBody, SourcedFact, UncertainFact


def _prefer(docs: list[DocHit]) -> DocHit:
    for doc in docs:
        if doc.category == "pm":
            return doc
    return docs[0]


def _with_line(docs: list[DocHit], getter) -> list[DocHit]:
    return [doc for doc in docs if getter(doc)]


def _conflicts(docs: list[DocHit]) -> list[ConflictNote]:
    notes: list[ConflictNote] = []
    fields = (
        ("uat", "UAT sign-off", lambda d: d.uat_line),
        ("release", "planned release", lambda d: d.release_line),
        ("risk", "delivery risk", lambda d: d.risk_line),
    )
    for field, label, getter in fields:
        groups: dict[str, list[DocHit]] = {}
        for doc in _with_line(docs, getter):
            groups.setdefault(getter(doc), []).append(doc)
        if len(groups) < 2:
            continue
        passages = list(groups)
        doc_ids: list[str] = []
        for bucket in groups.values():
            doc_ids.extend(d.doc_id for d in bucket)
        notes.append(
            ConflictNote(
                field=field,
                doc_ids=doc_ids,
                passages=passages,
                summary=f"Tai lieu lech nhau ve {label}. Cite ca hai nhom, khong chon mot ngay.",
            )
        )
    return notes


def _milestone(docs: list[DocHit], conflicts: list[ConflictNote], field: str, label: str, line) -> SourcedFact | None:
    if any(c.field == field for c in conflicts):
        return None
    candidates = _with_line(docs, line)
    if not candidates:
        return None
    doc = _prefer(candidates)
    return SourcedFact(
        text=f"{label}: {line(doc)} Nguon {doc.doc_id}.",
        source_ids=[doc.doc_id],
        passage=line(doc),
    )


def build_report(
    project_id: str,
    sprint_id: int,
    as_of: date,
    docs: list[DocHit],
    issues: list[IssueRecord],
    health: dict | None = None,
) -> ReportBody:
    computed = analyze_sprint(issues, project_id, sprint_id, as_of)
    if health:
        blocked_keys = [row["issue_key"] for row in health.get("blocked") or []]
        overdue_keys = [row["issue_key"] for row in health.get("overdue") or []]
    else:
        blocked_keys = list(computed.blocked_keys)
        overdue_keys = list(computed.overdue_keys)
    health = computed
    by_key = {i.issue_key: i for i in issues}
    conflicts = _conflicts(docs)
    progress: list[SourcedFact] = []
    if issues:
        progress.append(
            SourcedFact(
                text=(
                    f"Sprint {sprint_id} cua {project_id}: {len(health.done_keys)}/{health.issue_count} "
                    f"issue Done, {len(blocked_keys)} blocker, {len(overdue_keys)} overdue "
                    f"tinh den {as_of.isoformat()}."
                ),
                source_ids=list(health.source_issue_keys),
                passage="; ".join(f"{i.issue_key}={i.status}" for i in issues),
            )
        )
    for field, label, line in (
        ("uat", "UAT sign-off", lambda d: d.uat_line),
        ("release", "Planned release", lambda d: d.release_line),
    ):
        fact = _milestone(docs, conflicts, field, label, line)
        if fact is not None:
            progress.append(fact)

    completed = [
        SourcedFact(
            text=f"Da xong {key}: {by_key[key].summary} ({by_key[key].assignee}).",
            source_ids=[key],
            passage=issue_passage(by_key[key], as_of),
        )
        for key in health.done_keys
    ]
    blockers = [
        SourcedFact(
            text=(
                f"Blocker {key}: {by_key[key].summary}; assignee {by_key[key].assignee}; "
                f"blocker={by_key[key].blocker or by_key[key].status}."
            ),
            source_ids=[key],
            passage=issue_passage(by_key[key], as_of),
        )
        for key in blocked_keys
        if key in by_key
    ]
    risks: list[SourcedFact] = []
    risk_docs = _with_line(docs, lambda d: d.risk_line)
    if risk_docs and not any(c.field == "risk" for c in conflicts):
        doc = _prefer(risk_docs)
        risks.append(
            SourcedFact(
                text=f"Risk da ghi trong tai lieu: {doc.risk_line}",
                source_ids=[doc.doc_id],
                passage=doc.risk_line,
            )
        )
    for key in overdue_keys:
        if key in blocked_keys or key not in by_key:
            continue
        issue = by_key[key]
        risks.append(
            SourcedFact(
                text=f"Overdue {key} due {issue.due_date}, status {issue.status}, assignee {issue.assignee}.",
                source_ids=[key],
                passage=issue_passage(issue, as_of),
            )
        )

    next_actions = []
    for issue in issues:
        if issue.status == "Done":
            continue
        flag = "overdue" if is_overdue(issue, as_of) else "open"
        next_actions.append(
            SourcedFact(
                text=f"Tiep theo ({flag}) {issue.issue_key}: {issue.summary} — {issue.assignee}.",
                source_ids=[issue.issue_key],
                passage=issue_passage(issue, as_of),
            )
        )

    uncertain = [
        UncertainFact(
            text="Chua co so gio con lai hoac ngay ket thuc sprint trong Jira/tai lieu.",
            reason="Khong co evidence cho forecast effort.",
        )
    ]
    if not issues:
        uncertain.append(UncertainFact(text="Sprint khong tra issue.", reason="Tool sprint tra rong."))
    if not risk_docs:
        uncertain.append(
            UncertainFact(
                text="Chua thay dong delivery risk trong chunk RAG.",
                reason="Retrieval khong tra passage risk.",
            )
        )
    if docs and not any(doc.uat_line for doc in docs):
        uncertain.append(
            UncertainFact(
                text="Chua thay ngay UAT trong chunk RAG.",
                reason="Retrieval khong tra passage UAT.",
            )
        )
    narrative = " ".join(fact.text for fact in progress[:1] + blockers[:2] + risks[:1])
    return ReportBody(
        progress=progress,
        completed=completed,
        blockers=blockers,
        risks=risks,
        next_actions=next_actions,
        uncertain=uncertain,
        conflicts=conflicts,
        narrative=narrative,
        evidence_issue_keys=list(health.source_issue_keys),
        evidence_doc_ids=[d.doc_id for d in docs],
    )
