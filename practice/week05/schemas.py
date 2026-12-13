"""Schema Pydantic cho Jira tools, sprint health, agent API."""

from __future__ import annotations

from datetime import date
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator

PROJECTS = ("ALPHA", "BETA", "GAMMA")
IssueStatus = Literal["To Do", "In Progress", "In Review", "Blocked", "Done"]
RunStatus = Literal["ok", "denied", "error"]


def _upper_project(value: str) -> str:
    value = (value or "").strip().upper()
    if value not in PROJECTS:
        raise ValueError(f"project_key phai thuoc {PROJECTS}")
    return value


class ProjectInfoArgs(BaseModel):
    project_key: str

    @field_validator("project_key")
    @classmethod
    def project_ok(cls, value: str) -> str:
        return _upper_project(value)


class SprintIssuesArgs(BaseModel):
    project_key: str
    sprint_id: int = Field(ge=1)

    @field_validator("project_key")
    @classmethod
    def project_ok(cls, value: str) -> str:
        return _upper_project(value)


class IssueDetailsArgs(BaseModel):
    issue_key: str = Field(min_length=3)

    @field_validator("issue_key")
    @classmethod
    def key_ok(cls, value: str) -> str:
        value = (value or "").strip().upper()
        if "-" not in value:
            raise ValueError("issue_key phai dang PROJECT-123")
        prefix = value.split("-", 1)[0]
        if prefix not in PROJECTS:
            raise ValueError(f"issue_key prefix phai thuoc {PROJECTS}")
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


class FlaggedIssue(BaseModel):
    issue_key: str
    status: str
    assignee: str
    due_date: str
    priority: str
    summary: str
    blocker: Optional[str] = None
    overdue: bool
    blocked: bool
    evidence: str


class SprintHealth(BaseModel):
    project_id: str
    sprint_id: int
    as_of: date
    issue_count: int
    overdue: list[FlaggedIssue] = []
    blocked: list[FlaggedIssue] = []
    source_issue_keys: list[str] = []


class ToolTrace(BaseModel):
    name: str
    args: dict[str, Any] = {}
    issue_keys: list[str] = []
    blocked: bool = False
    error: Optional[str] = None
    http_status: Optional[int] = None


class RunMeta(BaseModel):
    prompt_version: str
    model: str
    as_of: date
    allowed_project: str
    tool_calls: int


class AgentRunRequest(BaseModel):
    request: str = Field(min_length=1)
    project_id: str = Field(min_length=1)
    as_of: Optional[date] = None

    @field_validator("request")
    @classmethod
    def not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("request rong")
        return value

    @field_validator("project_id")
    @classmethod
    def project_ok(cls, value: str) -> str:
        return _upper_project(value)


class AnalyzeSprintRequest(BaseModel):
    project_id: str
    sprint_id: int = Field(default=12, ge=1)
    as_of: Optional[date] = None

    @field_validator("project_id")
    @classmethod
    def project_ok(cls, value: str) -> str:
        return _upper_project(value)


class EvidenceIssue(BaseModel):
    issue_key: str
    status: str
    assignee: str
    due_date: str
    evidence: str = ""


class AgentFinalOutput(BaseModel):
    """Structured final answer. SDK output_type. Fact lists are re-grounded in code."""

    status: RunStatus
    answer: str = Field(min_length=1)
    overdue: list[EvidenceIssue] = []
    blocked: list[EvidenceIssue] = []
    source_issue_keys: list[str] = []


class AgentRunResponse(BaseModel):
    status: RunStatus
    answer: str
    project_id: str
    traces: list[ToolTrace] = []
    health: Optional[SprintHealth] = None
    source_issues: list[IssueRecord] = []
    analysis: Optional[AgentFinalOutput] = None
    meta: Optional[RunMeta] = None
