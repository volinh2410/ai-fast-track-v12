"""Buoc 3: lap bao cao tu evidence. Moi fact gan nguon. Khong doan fact thieu."""

from __future__ import annotations

from datetime import date

from health import analyze_sprint, is_overdue
from health import issue_passage
from schemas import (
    ConflictNote,
    DocHit,
    EvidenceChunk,
    IssueRecord,
    ReportBody,
    SourcedFact,
    UncertainFact,
)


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
                summary=f"Tài liệu lệch nhau về {label}. Cite cả hai nhóm, không chọn một ngày.",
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
    value = line(doc).split(":", 1)[-1].strip().rstrip(".")
    pretty = "Ngày UAT" if field == "uat" else "Ngày release dự kiến"
    return SourcedFact(
        text=f"{pretty}: {value}. Nguồn {doc.doc_id}.",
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
    retrieval: dict | None = None,
    tool_traces: list[dict] | None = None,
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
                    f"Sprint {sprint_id} của {project_id}: {len(health.done_keys)}/{health.issue_count} "
                    f"việc đã xong, {len(blocked_keys)} blocker, {len(overdue_keys)} việc quá hạn "
                    f"tính đến {as_of.isoformat()}."
                ),
                source_ids=list(health.source_issue_keys),
                passage="; ".join(issue_passage(i, as_of) for i in issues),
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
            text=f"{key} đã xong: {by_key[key].summary}. Người làm: {by_key[key].assignee}.",
            source_ids=[key],
            passage=issue_passage(by_key[key], as_of),
        )
        for key in health.done_keys
    ]
    blockers = [
        SourcedFact(
            text=(
                f"{key} đang bị chặn: {by_key[key].summary}. "
                f"Người làm: {by_key[key].assignee}. Lý do: {by_key[key].blocker or by_key[key].status}."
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
                text=f"Rủi ro ghi trong tài liệu: {doc.risk_line}",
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
                text=f"{key} quá hạn từ {issue.due_date}. Trạng thái: {issue.status}. Người làm: {issue.assignee}.",
                source_ids=[key],
                passage=issue_passage(issue, as_of),
            )
        )

    next_actions = []
    for issue in issues:
        if issue.status == "Done":
            continue
        flag = "quá hạn" if is_overdue(issue, as_of) else "đang mở"
        next_actions.append(
            SourcedFact(
                text=f"{issue.issue_key}: {issue.summary}. Người làm: {issue.assignee}. Việc {flag}.",
                source_ids=[issue.issue_key],
                passage=issue_passage(issue, as_of),
            )
        )

    uncertain = [
        UncertainFact(
            text="Chưa có số giờ còn lại hoặc ngày kết thúc sprint trong Jira/tài liệu.",
            reason="Không có evidence để dự báo effort.",
        )
    ]
    if not issues:
        uncertain.append(UncertainFact(text="Sprint không trả issue.", reason="Tool sprint trả rỗng."))
    if not risk_docs:
        uncertain.append(
            UncertainFact(
                text="Chưa thấy dòng delivery risk trong tài liệu đã lấy.",
                reason="Retrieval không trả passage risk.",
            )
        )
    if docs and not any(doc.uat_line for doc in docs):
        uncertain.append(
            UncertainFact(
                text="Chưa thấy ngày UAT trong tài liệu đã lấy.",
                reason="Retrieval không trả passage UAT.",
            )
        )
    narrative = (
        f"Sprint {sprint_id} của {project_id}: {len(health.done_keys)}/{health.issue_count} việc đã xong. "
        f"Có {len(blocked_keys)} blocker và {len(overdue_keys)} việc quá hạn."
        if issues else
        f"Sprint {sprint_id} của {project_id} chưa có issue để lập báo cáo."
    )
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
        evidence_chunks=[EvidenceChunk(doc_id=d.doc_id, content=d.passage) for d in docs],
        evidence_issue_passages={i.issue_key: issue_passage(i, as_of) for i in issues},
        retrieval=retrieval or {},
        tool_traces=tool_traces or [],
    )
