"""
Tuan 4 – Knowledge Assistant (F01 / Gate 2)

Chay:
  uvicorn main:app --app-dir practice/week04 --reload --port 8004

Docs: http://127.0.0.1:8004/docs
"""

from __future__ import annotations

from typing import Optional

from fastapi import FastAPI, Header, HTTPException

from llm import LLMError
from rag import ask
from schemas import AskRequest, AskResponse

app = FastAPI(title="Week 4 Knowledge Assistant", version="0.2.0")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
def post_ask(
    body: AskRequest,
    x_allowed_project: Optional[str] = Header(
        default=None,
        description="Auth scope (giong mock Jira). Neu set, phai trung body.project_id.",
    ),
) -> AskResponse:
    """Hoi dap bam evidence + citation; loc project truoc top-k."""
    if x_allowed_project is not None:
        allowed = x_allowed_project.strip().upper()
        if not allowed:
            raise HTTPException(status_code=403, detail="X-Allowed-Project empty")
        if allowed != body.project_id:
            # Khong retrieve / khong goi LLM — mentor coi day la chặn trái quyền.
            raise HTTPException(
                status_code=403,
                detail=f"Forbidden: header project {allowed} != body project {body.project_id}",
            )
    try:
        return ask(
            question=body.question,
            project_id=body.project_id,
            requested_project=body.requested_project,
            top_k=body.top_k,
        )
    except LLMError as err:
        raise HTTPException(status_code=err.status_code, detail=err.message) from err
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e
