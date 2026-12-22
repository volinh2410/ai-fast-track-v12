"""Buoc 1: retrieval tuan 4 tren pgvector. Chi giu chunk dung project."""

from __future__ import annotations

import json

import w4_bridge
from config import DOCS_MANIFEST
from schemas import DocHit

REPORT_QUERY = (
    "weekly status delivery risk UAT sign-off date planned release sprint goals"
)
TOP_K = 5


class DocsError(Exception):
    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


def _line_starting(text: str, prefix: str) -> str:
    for line in text.splitlines():
        if line.startswith(prefix):
            return line.strip()
    return ""


def _categories() -> dict[str, str]:
    rows = json.loads(DOCS_MANIFEST.read_text(encoding="utf-8"))
    return {row["doc_id"]: row["category"] for row in rows}


def load_project_docs(project_id: str) -> tuple[list[DocHit], dict]:
    try:
        hits, trace = w4_bridge.retrieve_with_trace(REPORT_QUERY, project_id, top_k=TOP_K)
    except Exception as exc:
        raise DocsError(f"retrieval failed: {exc}") from exc

    categories = _categories()
    docs: list[DocHit] = []
    seen: set[str] = set()
    for hit in hits:
        if hit.project_id != project_id:
            raise DocsError(f"cross-project chunk {hit.doc_id}")
        if hit.doc_id in seen:
            continue
        seen.add(hit.doc_id)
        content = hit.content or ""
        docs.append(
            DocHit(
                doc_id=hit.doc_id,
                project_id=hit.project_id,
                title=hit.title or hit.doc_id,
                category=categories.get(hit.doc_id, ""),
                passage=content,
                uat_line=_line_starting(content, "UAT sign-off date:"),
                release_line=_line_starting(content, "Planned release:"),
                risk_line=_line_starting(content, "The main delivery risk is"),
            )
        )
    if not docs:
        raise DocsError(f"retrieval khong tra chunk cho {project_id}")
    return docs, trace.model_dump(mode="json")
