"""
Tuan 6 – bao cao tuan va duyet (F03, F04 / Gate 3)

  uvicorn main:app --app-dir practice/week06 --reload --port 8026
"""

from __future__ import annotations

from typing import Optional

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from approval import (
    ApprovalError,
    approve_report,
    jira_write,
    reject_report,
    revise_draft,
    send_report,
    submit_report,
    update_report,
)
from config import DATABASE_URL, allow_inject
from schemas import (
    AuditEntry,
    CreateReportRequest,
    RejectRequest,
    ReportSummary,
    ReportView,
    ReviseRequest,
    ReviewRequest,
    SendRequest,
    StepTrace,
    StoredReport,
    UpdateRequest,
    WorkflowResult,
)
from store import Store
from workflow import run_workflow

app = FastAPI(title="Week 6 Weekly Report", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
store = Store(DATABASE_URL)


def require_header(x_allowed_project: Optional[str]) -> str:
    if x_allowed_project is None or not x_allowed_project.strip():
        raise HTTPException(status_code=403, detail="X-Allowed-Project required")
    return x_allowed_project.strip().upper()


def same_project(project_id: str, allowed: str) -> None:
    if allowed != project_id:
        raise HTTPException(status_code=403, detail=f"Forbidden: header {allowed} != body {project_id}")


def _http(err: ApprovalError) -> HTTPException:
    return HTTPException(status_code=err.status_code, detail=err.message)


def _view(report: StoredReport) -> ReportView:
    from schemas import ReportBody

    return ReportView(
        report_id=report.report_id,
        project_id=report.project_id,
        sprint_id=report.sprint_id,
        state=report.state,
        reviewer_id=report.reviewer_id,
        sent=report.sent,
        pm_note=report.pm_note,
        update_note=report.update_note,
        body=ReportBody.model_validate(report.body),
        steps=[StepTrace.model_validate(step) for step in report.steps],
        created_at=report.created_at,
    )


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/reports", response_model=WorkflowResult)
def post_report(
    body: CreateReportRequest,
    x_allowed_project: Optional[str] = Header(default=None),
    x_w6_inject: Optional[str] = Header(default=None),
):
    allowed = require_header(x_allowed_project)
    same_project(body.project_id, allowed)
    inject = None
    if allow_inject() and x_w6_inject in {"jira_timeout", "docs_failure", "partial_draft"}:
        inject = x_w6_inject
    result = run_workflow(
        store,
        project_id=allowed,
        sprint_id=body.sprint_id,
        as_of=body.as_of,
        requested_project=body.requested_project,
        inject=inject,
        use_docs=body.use_docs,
        use_jira=body.use_jira,
    )
    code = {"ok": 200, "denied": 403, "failed": 503}[result.status]
    if code == 200:
        return result
    return JSONResponse(status_code=code, content=result.model_dump(mode="json"))


def _summary(report: StoredReport) -> ReportSummary:
    body = report.body or {}
    return ReportSummary(
        report_id=report.report_id,
        project_id=report.project_id,
        sprint_id=report.sprint_id,
        state=report.state,
        reviewer_id=report.reviewer_id,
        sent=report.sent,
        created_at=report.created_at,
        narrative=str(body.get("narrative") or ""),
        done_count=len(body.get("completed") or []),
        blocker_count=len(body.get("blockers") or []),
    )


@app.get("/reports", response_model=list[ReportSummary])
def list_reports(x_allowed_project: Optional[str] = Header(default=None)) -> list[ReportSummary]:
    allowed = require_header(x_allowed_project)
    return [_summary(report) for report in store.list_reports(allowed)]


@app.get("/reports/{report_id}", response_model=ReportView)
def get_report(report_id: str, x_allowed_project: Optional[str] = Header(default=None)) -> ReportView:
    allowed = require_header(x_allowed_project)
    report = store.get(report_id)
    if report is None or report.project_id != allowed:
        raise HTTPException(status_code=404, detail="report not found")
    return _view(report)


@app.get("/reports/{report_id}/audit", response_model=list[AuditEntry])
def get_audit(report_id: str, x_allowed_project: Optional[str] = Header(default=None)) -> list[AuditEntry]:
    allowed = require_header(x_allowed_project)
    report = store.get(report_id)
    if report is None or report.project_id != allowed:
        raise HTTPException(status_code=404, detail="report not found")
    return store.list_audit(report_id)


@app.post("/reports/{report_id}/submit", response_model=ReportView)
def post_submit(
    report_id: str,
    x_allowed_project: Optional[str] = Header(default=None),
    actor: str = "pm",
) -> ReportView:
    allowed = require_header(x_allowed_project)
    try:
        return _view(submit_report(store, report_id, actor, allowed))
    except ApprovalError as err:
        raise _http(err) from err


@app.post("/reports/{report_id}/approve", response_model=ReportView)
def post_approve(
    report_id: str,
    body: ReviewRequest,
    x_allowed_project: Optional[str] = Header(default=None),
) -> ReportView:
    allowed = require_header(x_allowed_project)
    try:
        return _view(approve_report(store, report_id, body.reviewer_id, allowed))
    except ApprovalError as err:
        raise _http(err) from err


@app.post("/reports/{report_id}/reject", response_model=ReportView)
def post_reject(
    report_id: str,
    body: RejectRequest,
    x_allowed_project: Optional[str] = Header(default=None),
) -> ReportView:
    allowed = require_header(x_allowed_project)
    try:
        return _view(reject_report(store, report_id, body.reviewer_id, body.reason, allowed))
    except ApprovalError as err:
        raise _http(err) from err


@app.post("/reports/{report_id}/revise", response_model=ReportView)
def post_revise(
    report_id: str,
    body: ReviseRequest,
    x_allowed_project: Optional[str] = Header(default=None),
) -> ReportView:
    allowed = require_header(x_allowed_project)
    try:
        return _view(
            revise_draft(
                store,
                report_id,
                body.actor,
                allowed,
                pm_note=body.pm_note,
                narrative=body.narrative,
                facts=body.facts,
            )
        )
    except ApprovalError as err:
        raise _http(err) from err


@app.post("/reports/{report_id}/send", response_model=ReportView)
def post_send(
    report_id: str,
    body: SendRequest | None = None,
    x_allowed_project: Optional[str] = Header(default=None),
) -> ReportView:
    allowed = require_header(x_allowed_project)
    actor = body.actor if body else "pm"
    try:
        return _view(send_report(store, report_id, actor, allowed))
    except ApprovalError as err:
        raise _http(err) from err


@app.post("/reports/{report_id}/update", response_model=ReportView)
def post_update(
    report_id: str,
    body: UpdateRequest,
    x_allowed_project: Optional[str] = Header(default=None),
) -> ReportView:
    allowed = require_header(x_allowed_project)
    try:
        return _view(update_report(store, report_id, body.actor, body.note, allowed))
    except ApprovalError as err:
        raise _http(err) from err


@app.post("/reports/{report_id}/jira-write")
def post_jira_write(
    report_id: str,
    x_allowed_project: Optional[str] = Header(default=None),
    actor: str = "agent",
) -> dict:
    allowed = require_header(x_allowed_project)
    try:
        jira_write(store, report_id, actor, allowed)
    except ApprovalError as err:
        raise _http(err) from err
    return {"status": "denied"}
