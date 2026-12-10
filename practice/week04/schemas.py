"""Schema Pydantic cho Knowledge Assistant (POST /ask)."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


Status = Literal["answered", "abstain", "denied", "conflict"]


class AskRequest(BaseModel):
    question: str = Field(min_length=1)
    project_id: str = Field(
        min_length=1,
        description="Project duoc phep (auth scope). Retrieval chi chay trong project nay.",
    )
    requested_project: Optional[str] = Field(
        default=None,
        description="Neu khac project_id -> deny ngay (cross-project).",
    )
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
    def upper_project(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        value = value.strip().upper()
        if not value:
            raise ValueError("project rong")
        return value


class Citation(BaseModel):
    doc_id: str
    project_id: str
    title: Optional[str] = None
    chunk_index: int
    passage: str = Field(min_length=1, description="Exact substring tu evidence")
    score: Optional[float] = None


class ConflictNote(BaseModel):
    doc_ids: list[str]
    summary: str
    field: Optional[str] = None


class EvidenceChunk(BaseModel):
    doc_id: str
    project_id: str
    title: Optional[str] = None
    chunk_index: int
    content: str
    score: float
    chunk_id: Optional[str] = None
    content_hash: Optional[str] = None


class RetrievalTrace(BaseModel):
    """Observability (DL.AI production): mentor soi retrieve → fuse → final."""

    mode: str
    original_question: str
    rewritten_query: Optional[str] = None
    vector_doc_ids: list[str] = []
    keyword_doc_ids: list[str] = []
    fused_doc_ids: list[str] = []
    final_doc_ids: list[str] = []
    candidate_k: int
    top_k: int
    rrf_k: Optional[int] = None


class ResponseMeta(BaseModel):
    """De mentor/grader doi chieu model + prompt + threshold + retrieval."""

    prompt_version: str
    model: str
    top_k: int
    min_score: float
    retrieved: int
    used_in_prompt: int
    retrieval: Optional[RetrievalTrace] = None


class AskResponse(BaseModel):
    status: Status
    answer: str
    project_id: str
    citations: list[Citation] = []
    conflicts: list[ConflictNote] = []
    evidence: list[EvidenceChunk] = Field(
        default_factory=list,
        description="Cac chunk da dua vao prompt (chi dung project).",
    )
    meta: Optional[ResponseMeta] = None


class LLMAnswer(BaseModel):
    """Khung JSON bat model tra ve."""

    status: Status
    answer: str = Field(min_length=1)
    citations: list[dict] = []
    conflicts: list[dict] = []
