"""Schema Pydantic cho API /search."""

from __future__ import annotations

from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    question: str = Field(min_length=1)
    project_id: str = Field(min_length=1, description="Bat buoc: chi search trong project nay")
    top_k: int = Field(default=5, ge=1, le=20)


class SearchHit(BaseModel):
    doc_id: str
    project_id: str
    category: str | None = None
    title: str | None = None
    chunk_index: int
    content: str
    char_start: int
    char_end: int
    score: float  # cosine similarity = 1 - distance


class SearchResponse(BaseModel):
    project_id: str
    top_k: int
    hits: list[SearchHit]
