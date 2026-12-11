"""
Tuan 3 – API tim tai lieu (pgvector)

Chay:
  uvicorn main:app --app-dir practice/week03 --reload --port 8003

Docs: http://127.0.0.1:8003/docs
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException

from schemas import SearchRequest, SearchResponse
from search import search

app = FastAPI(title="Week 3 Document Search", version="0.1.0")


@app.get("/health")
def health() -> dict:
    """Kiem tra API con song."""
    return {"status": "ok"}


@app.post("/search", response_model=SearchResponse)
def post_search(body: SearchRequest) -> SearchResponse:
    """Search top-k trong dung project_id (loc truoc khi xep hang)."""
    try:
        return search(body.question, body.project_id, body.top_k)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e
