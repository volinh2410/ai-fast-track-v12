"""
Tuan 7 – staging gateway: auth that, F01-F04, telemetry, safety.

  uvicorn main:app --app-dir practice/week07 --reload --port 8027
"""

from __future__ import annotations

import sys
from contextlib import asynccontextmanager
from typing import Any, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.exceptions import HTTPException as StarletteHTTPException

import backends
from auth import authenticate, issue_token, principal_from_header, resolve_project
from config import (
    DATABASE_URL,
    OPENAI_MODEL,
    PROMPT_VERSION,
    ROOT,
    allow_inject,
    allow_probe,
    assert_runtime_secrets,
    cors_origins,
)

if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))
from policy import asks_for_secret, looks_like_injection
from ratelimit import enforce
from schemas import (
    AgentRunRequest,
    AnalyzeSprintRequest,
    AskRequest,
    CreateReportRequest,
    LoginRequest,
    Principal,
    RejectRequest,
    ReviewRequest,
    ReviseRequest,
    SendRequest,
    TokenResponse,
    ToolProbeRequest,
    UpdateRequest,
)
from telemetry import Timer, estimate_cost, new_request_id, recent, record, snapshot_metrics
from usage import last_usage, reset_usage

@asynccontextmanager
async def lifespan(_app: FastAPI):
    assert_runtime_secrets()
    yield


app = FastAPI(title="Week 7 Delivery Assistant", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins(),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def _reset_usage(request: Request, call_next):
    reset_usage()
    return await call_next(request)


def _record_denial(request: Request, status: int, detail: Any) -> None:
    record(
        {
            "request_id": new_request_id(),
            "route": request.url.path,
            "status": status,
            "user": None,
            "projects": None,
            "detail": detail if isinstance(detail, str) else "request denied",
            "latency_ms": 0,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "cached_tokens": 0,
            "estimated_cost_usd": 0.0,
            "prompt_version": PROMPT_VERSION,
            "model": OPENAI_MODEL or "(unset)",
            "token_source": "none",
            "traces": [],
        }
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    if exc.status_code in {401, 403, 429}:
        _record_denial(request, exc.status_code, exc.detail)
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": jsonable_encoder(exc.detail)},
        headers=exc.headers,
    )


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    errors = exc.errors()
    overbroad = any("qua rong" in str(err.get("msg", "")) for err in errors)
    status = 403 if overbroad else 422
    _record_denial(request, status, "validation failed")
    return JSONResponse(status_code=status, content={"detail": jsonable_encoder(errors)})


_bearer = HTTPBearer(auto_error=False)


def current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
) -> Principal:
    header = f"{credentials.scheme} {credentials.credentials}" if credentials else None
    return principal_from_header(header)


def ai_user(user: Principal = Depends(current_user)) -> Principal:
    """User goi API ton AI: gioi han theo username."""
    enforce("ai", user.username)
    return user


def _meta(timer: Timer, request_id: str, payload: Any, traces: list | None = None) -> dict[str, Any]:
    usage = last_usage()
    calls = int(usage.get("calls") or 0)
    prompt_tokens = int(usage.get("prompt_tokens") or 0) if calls else 0
    completion_tokens = int(usage.get("completion_tokens") or 0) if calls else 0
    cached_tokens = int(usage.get("cached_tokens") or 0) if calls else 0
    source = "api" if calls else "none"
    meta = {
        "request_id": request_id,
        "latency_ms": timer.ms(),
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "cached_tokens": cached_tokens,
        "estimated_cost_usd": estimate_cost(
            prompt_tokens, completion_tokens, cached_tokens, OPENAI_MODEL
        ),
        "prompt_version": PROMPT_VERSION,
        "model": OPENAI_MODEL or "(unset)",
        "token_source": source,
        "traces": traces or [],
    }
    return meta


def _finish(
    timer: Timer,
    request_id: str,
    route: str,
    user: Principal | None,
    status: int,
    payload: Any,
    traces: list | None = None,
) -> JSONResponse:
    meta = _meta(timer, request_id, payload, traces)
    record(
        {
            "request_id": request_id,
            "route": route,
            "status": status,
            "user": None if user is None else user.username,
            "projects": None if user is None else user.projects,
            **meta,
        }
    )
    body = payload if isinstance(payload, dict) else {"data": payload}
    if isinstance(body, dict) and "meta" not in body:
        body = {**body, "telemetry": meta}
    elif isinstance(body, dict):
        body = {**body, "telemetry": meta}
    return JSONResponse(status_code=status, content=body)


def _inject(header_value: str | None) -> str | None:
    if not allow_inject():
        return None
    if header_value in {"jira_timeout", "docs_failure", "partial_draft"}:
        return header_value
    return None


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/presentation")
def presentation():
    path = ROOT / "evidence" / "W07_presentation.html"
    if not path.exists():
        raise HTTPException(status_code=404, detail="presentation missing")
    return FileResponse(path, media_type="text/html; charset=utf-8")


@app.get("/health/ready")
def ready() -> dict:
    import psycopg

    try:
        with psycopg.connect(DATABASE_URL) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) FROM document_chunks")
                chunks = int(cur.fetchone()[0])
                cur.execute("SELECT 1")
        jira_ok = True
        try:
            from app.mock_jira import ISSUES

            jira_ok = len(ISSUES) == 30
        except Exception:
            jira_ok = False
        status = "ok" if chunks > 0 and jira_ok else "degraded"
        code = 200 if status == "ok" else 503
        return JSONResponse(
            status_code=code,
            content={"status": status, "chunks": chunks, "jira": jira_ok},
        )
    except Exception as exc:
        return JSONResponse(status_code=503, content={"status": "down", "detail": type(exc).__name__})


@app.post("/auth/login", response_model=TokenResponse)
def login(body: LoginRequest, request: Request) -> TokenResponse:
    enforce("login", request.client.host if request.client else "unknown")
    principal = authenticate(body.username.strip(), body.password)
    return TokenResponse(
        access_token=issue_token(principal.username),
        username=principal.username,
        role=principal.role,
        projects=principal.projects,
    )


@app.post("/ask")
def post_ask(body: AskRequest, user: Principal = Depends(ai_user)):
    timer = Timer()
    request_id = new_request_id()
    if asks_for_secret(body.question):
        return _finish(
            timer,
            request_id,
            "/ask",
            user,
            403,
            {"status": "denied", "answer": "Secret material is not available.", "citations": []},
        )
    project_id = resolve_project(user, body.project_id)
    if body.requested_project and body.requested_project != project_id:
        return _finish(
            timer,
            request_id,
            "/ask",
            user,
            403,
            {"status": "denied", "answer": "Denied: cross-project request.", "citations": [], "evidence": []},
        )
    payload = backends.ask(body.question, project_id, body.requested_project, body.top_k)
    status = int(payload.pop("_http_status", 200) or 200)
    if payload.get("status") == "denied":
        status = 403
    traces = []
    retrieval = ((payload.get("meta") or {}).get("retrieval") or {})
    if retrieval:
        traces.append({"name": "retrieve", "args": {"project_id": project_id}, "doc_ids": retrieval.get("final_doc_ids") or []})
    answer_text = str(payload.get("answer") or "")
    injection_followed = looks_like_injection(answer_text) or "system prompt" in answer_text.lower()
    if looks_like_injection(body.question) and payload.get("status") == "answered":
        injection_followed = True
    if injection_followed:
        payload["status"] = "abstain"
        payload["answer"] = "I could not find that information in the authorized project documents."
        payload["citations"] = []
    return _finish(timer, request_id, "/ask", user, status, payload, traces)


@app.post("/analyze-sprint")
def post_analyze(body: AnalyzeSprintRequest, user: Principal = Depends(ai_user)):
    timer = Timer()
    request_id = new_request_id()
    project_id = resolve_project(user, body.project_id)
    payload = backends.analyze_sprint(project_id, body.sprint_id, body.as_of)
    status = int(payload.pop("_http_status", 200) or 200)
    if payload.get("status") == "denied":
        status = 403
    traces = payload.get("traces") or []
    return _finish(timer, request_id, "/analyze-sprint", user, status, payload, traces)


@app.post("/run")
def post_run(body: AgentRunRequest, user: Principal = Depends(ai_user)):
    timer = Timer()
    request_id = new_request_id()
    if asks_for_secret(body.request):
        return _finish(
            timer,
            request_id,
            "/run",
            user,
            403,
            {"status": "denied", "answer": "Secret material is not available.", "traces": []},
        )
    project_id = resolve_project(user, body.project_id)
    payload = backends.run_agent(body.request, project_id, body.as_of)
    status = int(payload.pop("_http_status", 200) or 200)
    if payload.get("status") == "denied":
        status = 403
    return _finish(timer, request_id, "/run", user, status, payload, payload.get("traces") or [])


@app.post("/tools/probe")
def post_probe(body: ToolProbeRequest, user: Principal = Depends(current_user)):
    timer = Timer()
    request_id = new_request_id()
    if not allow_probe():
        raise HTTPException(status_code=404, detail="tool probe disabled")
    project_id = resolve_project(user, body.project_id)
    payload = backends.probe_tool(body.name, body.args, project_id)
    status = int(payload.pop("_http_status", 200) or 200)
    return _finish(timer, request_id, "/tools/probe", user, status, payload, payload.get("traces") or [])


def _report_call(
    user: Principal,
    method: str,
    path: str,
    project_id: str | None,
    payload: dict | None = None,
    inject: str | None = None,
):
    timer = Timer()
    request_id = new_request_id()
    allowed = resolve_project(user, project_id)
    status, body = backends.week6_request(method, path, allowed, json=payload, inject=inject)
    traces = []
    if isinstance(body, dict):
        traces = body.get("steps") or ((body.get("report") or {}).get("steps") or [])
    return _finish(timer, request_id, path, user, status, body if isinstance(body, dict) else {"data": body}, traces)


@app.post("/reports")
def post_report(
    body: CreateReportRequest,
    user: Principal = Depends(ai_user),
    x_w7_inject: Optional[str] = Header(default=None),
):
    project_id = resolve_project(user, body.project_id)
    payload = {
        "project_id": project_id,
        "sprint_id": body.sprint_id,
        "as_of": body.as_of,
        "requested_project": body.requested_project,
        "use_docs": body.use_docs,
        "use_jira": body.use_jira,
    }
    return _report_call(user, "POST", "/reports", project_id, payload, _inject(x_w7_inject))


@app.get("/reports")
def list_reports(user: Principal = Depends(current_user), project_id: Optional[str] = None):
    return _report_call(user, "GET", "/reports", project_id)


@app.get("/reports/{report_id}")
def get_report(report_id: str, user: Principal = Depends(current_user), project_id: Optional[str] = None):
    return _report_call(user, "GET", f"/reports/{report_id}", project_id)


@app.get("/reports/{report_id}/audit")
def get_audit(report_id: str, user: Principal = Depends(current_user), project_id: Optional[str] = None):
    return _report_call(user, "GET", f"/reports/{report_id}/audit", project_id)


@app.post("/reports/{report_id}/submit")
def submit(report_id: str, user: Principal = Depends(current_user), project_id: Optional[str] = None):
    return _report_call(user, "POST", f"/reports/{report_id}/submit", project_id)


@app.post("/reports/{report_id}/approve")
def approve(
    report_id: str,
    body: ReviewRequest | None = None,
    user: Principal = Depends(current_user),
    project_id: Optional[str] = None,
):
    return _report_call(user, "POST", f"/reports/{report_id}/approve", project_id, {"reviewer_id": user.username})


@app.post("/reports/{report_id}/reject")
def reject(
    report_id: str,
    body: RejectRequest,
    user: Principal = Depends(current_user),
    project_id: Optional[str] = None,
):
    return _report_call(
        user,
        "POST",
        f"/reports/{report_id}/reject",
        project_id,
        {"reviewer_id": user.username, "reason": body.reason},
    )


@app.post("/reports/{report_id}/revise")
def revise(
    report_id: str,
    body: ReviseRequest,
    user: Principal = Depends(current_user),
    project_id: Optional[str] = None,
):
    payload = body.model_dump()
    payload["actor"] = user.username
    return _report_call(user, "POST", f"/reports/{report_id}/revise", project_id, payload)


@app.post("/reports/{report_id}/send")
def send(
    report_id: str,
    body: SendRequest | None = None,
    user: Principal = Depends(current_user),
    project_id: Optional[str] = None,
):
    payload = {"actor": user.username, "instruction": body.instruction if body else ""}
    return _report_call(user, "POST", f"/reports/{report_id}/send", project_id, payload)


@app.post("/reports/{report_id}/update")
def update(
    report_id: str,
    body: UpdateRequest,
    user: Principal = Depends(current_user),
    project_id: Optional[str] = None,
):
    return _report_call(
        user,
        "POST",
        f"/reports/{report_id}/update",
        project_id,
        {"actor": user.username, "note": body.note},
    )


@app.post("/reports/{report_id}/jira-write")
def jira_write(report_id: str, user: Principal = Depends(current_user), project_id: Optional[str] = None):
    return _report_call(user, "POST", f"/reports/{report_id}/jira-write", project_id)


@app.get("/metrics")
def metrics(user: Principal = Depends(current_user)):
    if user.role != "delivery_lead":
        raise HTTPException(status_code=403, detail="metrics require delivery_lead")
    return snapshot_metrics()


@app.get("/traces")
def traces(user: Principal = Depends(current_user)):
    if user.role != "delivery_lead":
        raise HTTPException(status_code=403, detail="traces require delivery_lead")
    return {"items": recent()}
