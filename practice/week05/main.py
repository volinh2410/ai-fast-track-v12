"""
Tuan 5 – Jira Analysis Agent (F02)

Chay mock Jira truoc:
  uvicorn app.mock_jira:app --reload --port 8001

Roi:
  uvicorn main:app --app-dir practice/week05 --reload --port 8025

Docs: http://127.0.0.1:8025/docs
"""

from __future__ import annotations

from typing import Optional

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from agent import AgentError, analyze_sprint, run_agent
from schemas import AgentRunRequest, AgentRunResponse, AnalyzeSprintRequest

app = FastAPI(title="Week 5 Jira Analysis Agent", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def require_project_header(project_id: str, x_allowed_project: Optional[str]) -> str:
    if x_allowed_project is None or not x_allowed_project.strip():
        raise HTTPException(status_code=403, detail="X-Allowed-Project required")
    allowed = x_allowed_project.strip().upper()
    if allowed != project_id:
        raise HTTPException(
            status_code=403,
            detail=f"Forbidden: header project {allowed} != body project {project_id}",
        )
    return allowed


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/run", response_model=AgentRunResponse)
def post_run(
    body: AgentRunRequest,
    x_allowed_project: Optional[str] = Header(default=None),
) -> AgentRunResponse:
    allowed = require_project_header(body.project_id, x_allowed_project)
    try:
        return run_agent(body.request, allowed, body.as_of)
    except AgentError as err:
        raise HTTPException(status_code=err.status_code, detail=err.message) from err


@app.post("/analyze-sprint", response_model=AgentRunResponse)
def post_analyze_sprint(
    body: AnalyzeSprintRequest,
    x_allowed_project: Optional[str] = Header(default=None),
) -> AgentRunResponse:
    allowed = require_project_header(body.project_id, x_allowed_project)
    try:
        return analyze_sprint(allowed, body.sprint_id, body.as_of)
    except AgentError as err:
        raise HTTPException(status_code=err.status_code, detail=err.message) from err
