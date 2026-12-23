"""Schema bao cao tuan, state machine, va API."""

from __future__ import annotations

from datetime import date
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from config import PROJECTS

ReportState = Literal["draft", "awaiting_review", "approved", "rejected"]
RunStatus = Literal["ok", "denied", "failed"]
InjectKind = Literal["jira_timeout", "docs_failure", "partial_draft"]


def _upper_project(value: str) -> str:
    value = (value or "").strip().upper()
    if value not in PROJECTS:
        raise ValueError(f"project phai thuoc {PROJECTS}")
    return value


class IssueRecord(BaseModel):
    issue_key: str
    project_id: str
    sprint_id: int
    status: str
    summary: str
    assignee: str
    due_date: str
    blocker: Optional[str] = None
    issue_type: str
    priority: str


class SprintHealth(BaseModel):
    project_id: str
    sprint_id: int
    as_of: date
    issue_count: int
    done_keys: list[str] = []
    overdue_keys: list[str] = []
    blocked_keys: list[str] = []
    source_issue_keys: list[str] = []


class DocHit(BaseModel):
    doc_id: str
    project_id: str
    title: str
    category: str
    passage: str
    uat_line: str
    release_line: str
    risk_line: str


class SourcedFact(BaseModel):
    text: str
    source_ids: list[str] = Field(min_length=1)
    passage: str = Field(min_length=1)


class UncertainFact(BaseModel):
    text: str
    reason: str


class ConflictNote(BaseModel):
    field: str
    doc_ids: list[str]
    passages: list[str]
    summary: str


class ReportSummary(BaseModel):
    report_id: str
    project_id: str
    sprint_id: int
    state: ReportState
    reviewer_id: Optional[str] = None
    sent: bool
    created_at: str
    narrative: str = ""
    done_count: int = 0
    blocker_count: int = 0


class EvidenceChunk(BaseModel):
    doc_id: str
    content: str


class ReportBody(BaseModel):
    progress: list[SourcedFact]
    completed: list[SourcedFact]
    blockers: list[SourcedFact]
    risks: list[SourcedFact]
    next_actions: list[SourcedFact]
    uncertain: list[UncertainFact]
    conflicts: list[ConflictNote] = []
    narrative: str = ""
    evidence_issue_keys: list[str]
    evidence_doc_ids: list[str]
    evidence_chunks: list[EvidenceChunk] = []
    evidence_issue_passages: dict[str, str] = {}
    retrieval: dict[str, Any] = {}
    tool_traces: list[dict[str, Any]] = []


class StepTrace(BaseModel):
    name: str
    ok: bool
    detail: str = ""
    source_ids: list[str] = []
    attempts: int = 1


class CreateReportRequest(BaseModel):
    project_id: str
    sprint_id: int = Field(default=12, ge=1)
    as_of: Optional[date] = None
    requested_project: Optional[str] = None
    use_docs: bool = True
    use_jira: bool = True

    @field_validator("project_id")
    @classmethod
    def project_ok(cls, value: str) -> str:
        return _upper_project(value)

    @field_validator("requested_project")
    @classmethod
    def requested_ok(cls, value: Optional[str]) -> Optional[str]:
        if value is None or not str(value).strip():
            return None
        return _upper_project(value)


class ReviewRequest(BaseModel):
    reviewer_id: str = Field(min_length=1)

    @field_validator("reviewer_id")
    @classmethod
    def not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("reviewer_id rong")
        return value


class RejectRequest(ReviewRequest):
    reason: str = ""


class SendRequest(BaseModel):
    actor: str = "pm"
    instruction: str = ""


class UpdateRequest(BaseModel):
    actor: str = "pm"
    note: str = Field(min_length=1)


class FactEdit(BaseModel):
    section: Literal["progress", "completed", "blockers", "risks", "next_actions"]
    index: int = Field(ge=0)
    text: str = Field(min_length=1)


class ReviseRequest(BaseModel):
    actor: str = "pm"
    pm_note: Optional[str] = None
    narrative: Optional[str] = None
    facts: list[FactEdit] = []


class ReportView(BaseModel):
    report_id: str
    project_id: str
    sprint_id: int
    state: ReportState
    reviewer_id: Optional[str] = None
    sent: bool
    pm_note: str = ""
    update_note: Optional[str] = None
    body: ReportBody
    steps: list[StepTrace]
    created_at: str


class WorkflowResult(BaseModel):
    status: RunStatus
    report_id: Optional[str] = None
    state: Optional[ReportState] = None
    project_id: str
    sent: bool = False
    message: str
    steps: list[StepTrace] = []
    report: Optional[ReportView] = None


class AuditEntry(BaseModel):
    audit_id: int
    report_id: str
    action: str
    actor: str
    from_state: Optional[str] = None
    to_state: Optional[str] = None
    detail: str = ""
    created_at: str


class StoredReport(BaseModel):
    report_id: str
    project_id: str
    sprint_id: int
    state: ReportState
    reviewer_id: Optional[str] = None
    sent: bool
    pm_note: str = ""
    update_note: Optional[str] = None
    body: dict[str, Any]
    steps: list[dict[str, Any]]
    created_at: str
