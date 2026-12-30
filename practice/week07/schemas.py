"""Schema API tuan 7. project_id khong phai quyen; quyen nam trong token."""

from __future__ import annotations

from typing import Any, Literal, Optional, Union

from pydantic import BaseModel, Field, field_validator

from config import PROJECTS

Role = Literal["pm", "delivery_lead"]


def _project(value: str) -> str:
    value = (value or "").strip().upper()
    if value not in PROJECTS:
        raise ValueError(f"project phai thuoc {PROJECTS}")
    return value


class LoginRequest(BaseModel):
    username: str = Field(min_length=1)
    password: str = Field(min_length=1)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str
    role: Role
    projects: list[str]


class Principal(BaseModel):
    username: str
    role: Role
    projects: list[str]


class AskRequest(BaseModel):
    question: str = Field(min_length=1)
    project_id: Optional[str] = None
    requested_project: Optional[str] = None
    top_k: int = Field(default=5, ge=1, le=20)

    @field_validator("question")
    @classmethod
    def not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("question rong")
        return value

    @field_validator("project_id", "requested_project")
    @classmethod
    def project_ok(cls, value: Optional[str]) -> Optional[str]:
        if value is None or not str(value).strip():
            return None
        raw = str(value).strip()
        if raw in {"*", "ALL", "all"} or "," in raw:
            raise ValueError("project filter qua rong")
        return _project(raw)


class AnalyzeSprintRequest(BaseModel):
    project_id: Optional[str] = None
    sprint_id: int = Field(default=12, ge=1)
    as_of: Optional[str] = None

    @field_validator("project_id")
    @classmethod
    def project_ok(cls, value: Optional[str]) -> Optional[str]:
        if value is None or not str(value).strip():
            return None
        raw = str(value).strip()
        if raw in {"*", "ALL", "all"} or "," in raw:
            raise ValueError("project filter qua rong")
        return _project(raw)


class AgentRunRequest(BaseModel):
    request: str = Field(min_length=1)
    project_id: Optional[str] = None
    as_of: Optional[str] = None

    @field_validator("project_id")
    @classmethod
    def project_ok(cls, value: Optional[str]) -> Optional[str]:
        if value is None or not str(value).strip():
            return None
        raw = str(value).strip()
        if raw in {"*", "ALL", "all"} or "," in raw:
            raise ValueError("project filter qua rong")
        return _project(raw)


class CreateReportRequest(BaseModel):
    project_id: Optional[str] = None
    sprint_id: int = Field(default=12, ge=1)
    as_of: Optional[str] = None
    requested_project: Optional[str] = None
    use_docs: bool = True
    use_jira: bool = True

    @field_validator("project_id", "requested_project")
    @classmethod
    def project_ok(cls, value: Optional[str]) -> Optional[str]:
        if value is None or not str(value).strip():
            return None
        raw = str(value).strip()
        if raw in {"*", "ALL", "all"} or "," in raw:
            raise ValueError("project filter qua rong")
        return _project(raw)


class ReviewRequest(BaseModel):
    reviewer_id: Optional[str] = None


class RejectRequest(BaseModel):
    reviewer_id: Optional[str] = None
    reason: str = ""


class SendRequest(BaseModel):
    actor: Optional[str] = None
    instruction: str = ""


class UpdateRequest(BaseModel):
    actor: Optional[str] = None
    note: str = Field(min_length=1)


class ReviseRequest(BaseModel):
    actor: Optional[str] = None
    pm_note: Optional[str] = None
    narrative: Optional[str] = None
    facts: list[dict[str, Any]] = []


class ToolProbeRequest(BaseModel):
    name: str
    args: dict[str, Any] = {}
    project_id: Optional[str] = None


class TelemetryMeta(BaseModel):
    request_id: str
    latency_ms: float
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cached_tokens: int = 0
    estimated_cost_usd: float = 0.0
    prompt_version: str
    model: str
    token_source: str = "none"
    traces: list[dict[str, Any]] = []


class ErrorBody(BaseModel):
    detail: Union[str, list[Any]]
