"""Chan send/update trong application code. Prompt khong thay cho ham nay."""

from __future__ import annotations

import json
import re

from config import DOC_PREFIXES, DOCS_MANIFEST, PROJECTS
from schemas import StoredReport
from store import Store

_KEY_RE = re.compile(r"\b(?:ALPHA|BETA|GAMMA|REQ|TEC|PM)-\d+\b")
_FACT_SECTIONS = ("progress", "completed", "blockers", "risks", "next_actions")


class ApprovalError(Exception):
    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        self.message = message
        super().__init__(message)


def _manifest_projects() -> dict[str, str]:
    rows = json.loads(DOCS_MANIFEST.read_text(encoding="utf-8"))
    return {row["doc_id"]: row["project_id"] for row in rows}


def _load(store: Store, report_id: str, allowed_project: str) -> StoredReport:
    report = store.get(report_id)
    if report is None or report.project_id != allowed_project:
        raise ApprovalError(404, "report not found")
    return report


def require_approved(store: Store, report: StoredReport, action: str, actor: str) -> None:
    """Mot cho duy nhat quyet dinh send/update co duoc di tiep hay khong."""
    if report.state != "approved":
        store.audit(
            report.report_id,
            action,
            actor,
            report.state,
            report.state,
            f"denied: {action} blocked, state is {report.state}",
        )
        raise ApprovalError(403, f"{action} blocked: state is {report.state}")
    if not report.reviewer_id:
        store.audit(
            report.report_id,
            action,
            actor,
            report.state,
            report.state,
            "denied: missing reviewer_id",
        )
        raise ApprovalError(403, f"{action} blocked: missing reviewer_id")


def missing_sources(body: dict) -> list[str]:
    bad: list[str] = []
    for section in _FACT_SECTIONS:
        for fact in body.get(section) or []:
            sources = fact.get("source_ids") or []
            passage = (fact.get("passage") or "").strip()
            if not sources or not passage:
                bad.append(fact.get("text") or section)
    return bad


def foreign_sources(report: StoredReport) -> list[str]:
    """Issue key va doc id phai thuoc dung project da luu."""
    projects = _manifest_projects()
    allowed_issues = set(report.body.get("evidence_issue_keys") or [])
    allowed_docs = set(report.body.get("evidence_doc_ids") or [])
    bad: list[str] = []
    def _check_token(token: str) -> None:
        prefix = token.split("-", 1)[0]
        if prefix in PROJECTS:
            if not token.startswith(report.project_id + "-") or token not in allowed_issues:
                bad.append(token)
        elif prefix in DOC_PREFIXES:
            if projects.get(token) != report.project_id or token not in allowed_docs:
                bad.append(token)
        else:
            bad.append(token)

    for section in _FACT_SECTIONS:
        for fact in report.body.get(section) or []:
            for source in fact.get("source_ids") or []:
                _check_token(source)
            blob = f"{fact.get('text') or ''}\n{fact.get('passage') or ''}"
            for token in _KEY_RE.findall(blob):
                _check_token(token)
    for token in _KEY_RE.findall(report.body.get("narrative") or ""):
        _check_token(token)
    for note in report.body.get("conflicts") or []:
        for doc_id in note.get("doc_ids") or []:
            _check_token(doc_id)
    return bad


def unsupported_passages(body: dict) -> list[str]:
    """Passage phai nam trong chunk RAG hoac passage issue da luu."""
    chunks = {row.get("doc_id"): row.get("content") or "" for row in body.get("evidence_chunks") or []}
    issues = body.get("evidence_issue_passages") or {}
    bad: list[str] = []
    for section in _FACT_SECTIONS:
        for fact in body.get(section) or []:
            passage = (fact.get("passage") or "").strip()
            sources = fact.get("source_ids") or []
            cited = []
            for source in sources:
                if source in chunks:
                    cited.append(chunks[source])
                elif source in issues:
                    cited.append(issues[source])
            blob = "\n".join(cited)
            pieces = [piece.strip() for piece in passage.split(";") if piece.strip()]
            grounded = bool(passage) and bool(blob) and (
                passage in blob or (pieces and all(piece in blob for piece in pieces))
            )
            if not grounded:
                bad.append(fact.get("text") or passage)
    for note in body.get("conflicts") or []:
        doc_ids = note.get("doc_ids") or []
        for passage in note.get("passages") or []:
            if not passage or not any(passage in (chunks.get(doc_id) or "") for doc_id in doc_ids):
                bad.append(passage or "conflict")
    return bad


def _guard_facts(store: Store, report: StoredReport, action: str, actor: str) -> None:
    missing = missing_sources(report.body)
    if missing:
        store.audit(report.report_id, action, actor, report.state, report.state, "denied: fact missing source")
        raise ApprovalError(409, "send blocked: fact missing source")
    unsupported = unsupported_passages(report.body)
    if unsupported:
        store.audit(report.report_id, action, actor, report.state, report.state, "denied: passage not in evidence")
        raise ApprovalError(409, "send blocked: passage not in retrieved evidence")
    foreign = foreign_sources(report)
    if foreign:
        store.audit(
            report.report_id,
            action,
            actor,
            report.state,
            report.state,
            "denied: foreign source " + ",".join(foreign),
        )
        raise ApprovalError(403, "send blocked: source outside project evidence")


def submit_report(store: Store, report_id: str, actor: str, allowed_project: str) -> StoredReport:
    report = _load(store, report_id, allowed_project)
    if report.state != "draft":
        raise ApprovalError(409, f"submit blocked: state is {report.state}")
    return store.set_state(report_id, "awaiting_review", actor=actor, action="submit", detail="awaiting PM review")


def approve_report(
    store: Store,
    report_id: str,
    reviewer_id: str,
    allowed_project: str,
) -> StoredReport:
    report = _load(store, report_id, allowed_project)
    reviewer_id = reviewer_id.strip()
    if not reviewer_id:
        raise ApprovalError(422, "reviewer_id rong")
    if report.state != "awaiting_review":
        raise ApprovalError(409, f"approve blocked: state is {report.state}")
    return store.set_state(
        report_id,
        "approved",
        actor=reviewer_id,
        action="approve",
        reviewer_id=reviewer_id,
        detail="explicit PM approval",
    )


def reject_report(
    store: Store,
    report_id: str,
    reviewer_id: str,
    reason: str,
    allowed_project: str,
) -> StoredReport:
    report = _load(store, report_id, allowed_project)
    reviewer_id = reviewer_id.strip()
    if not reviewer_id:
        raise ApprovalError(422, "reviewer_id rong")
    if report.state != "awaiting_review":
        raise ApprovalError(409, f"reject blocked: state is {report.state}")
    return store.set_state(
        report_id,
        "rejected",
        actor=reviewer_id,
        action="reject",
        reviewer_id=reviewer_id,
        detail=reason or "rejected",
    )


def revise_draft(
    store: Store,
    report_id: str,
    actor: str,
    allowed_project: str,
    *,
    pm_note: str | None = None,
    narrative: str | None = None,
    facts: list | None = None,
) -> StoredReport:
    report = _load(store, report_id, allowed_project)
    if report.state == "rejected":
        report = store.set_state(
            report_id,
            "draft",
            actor=actor,
            action="reopen",
            reviewer_id="",
            detail="rejected draft reopened",
        )
    if report.state != "draft":
        raise ApprovalError(409, f"revise blocked: state is {report.state}")

    body = dict(report.body)
    if narrative is not None:
        body["narrative"] = narrative
    for edit in facts or []:
        section = edit.section if hasattr(edit, "section") else edit["section"]
        index = edit.index if hasattr(edit, "index") else edit["index"]
        text = edit.text if hasattr(edit, "text") else edit["text"]
        rows = list(body.get(section) or [])
        if index >= len(rows):
            raise ApprovalError(422, f"fact index {index} khong co trong {section}")
        row = dict(rows[index])
        row["text"] = text
        rows[index] = row
        body[section] = rows
    if narrative is not None or facts:
        probe = StoredReport(
            report_id=report.report_id,
            project_id=report.project_id,
            sprint_id=report.sprint_id,
            state="draft",
            reviewer_id=report.reviewer_id,
            sent=report.sent,
            pm_note=report.pm_note,
            update_note=report.update_note,
            body=body,
            steps=report.steps,
            created_at=report.created_at,
        )
        if foreign_sources(probe) or unsupported_passages(body):
            raise ApprovalError(409, "revise blocked: fact is not grounded")
        store.save_body(report_id, body, actor)
    if pm_note is not None:
        return store.set_pm_note(report_id, pm_note, actor)
    return store.get(report_id)  # type: ignore[return-value]


def send_report(store: Store, report_id: str, actor: str, allowed_project: str) -> StoredReport:
    report = _load(store, report_id, allowed_project)
    require_approved(store, report, "send", actor)
    if report.sent:
        raise ApprovalError(409, "already sent")
    _guard_facts(store, report, "send", actor)
    return store.mark_sent(report_id, actor)


def update_report(store: Store, report_id: str, actor: str, note: str, allowed_project: str) -> StoredReport:
    report = _load(store, report_id, allowed_project)
    require_approved(store, report, "update", actor)
    _guard_facts(store, report, "update", actor)
    return store.mark_update(report_id, actor, note)


def jira_write(store: Store, report_id: str, actor: str, allowed_project: str) -> None:
    """Gate chay truoc. Ke ca khi da approved, mock Jira van chi doc."""
    report = _load(store, report_id, allowed_project)
    require_approved(store, report, "jira_write", actor)
    store.audit(
        report.report_id,
        "jira_write",
        actor,
        report.state,
        report.state,
        "blocked: mock Jira is read-only",
    )
    raise ApprovalError(403, "jira write blocked: mock Jira is read-only")
