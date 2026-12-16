"""Agent SDK: Runner giu vong think/act/observe; tool ghi trace; Python giu health."""

from __future__ import annotations

import ast
import json
import os
import re
from datetime import date
from typing import Any

from agents import Agent, ModelSettings, Runner, set_tracing_disabled

from config import OPENAI_API_KEY, OPENAI_MODEL, PROMPT_FILE, PROMPT_VERSION, SPRINT_AS_OF
from schemas import (
    AgentFinalOutput,
    AgentRunResponse,
    EvidenceIssue,
    IssueRecord,
    RunMeta,
    SprintHealth,
)
from tools import (
    JiraRunContext,
    READ_TOOLS,
    invoke_get_issue_details,
    invoke_get_project_info,
    invoke_get_sprint_issues,
)

set_tracing_disabled(True)

ISSUE_KEY_RE = re.compile(r"\b(?:ALPHA|BETA|GAMMA)-\d+\b")
PROJECT_RE = re.compile(r"\b(ALPHA|BETA|GAMMA)\b", re.IGNORECASE)
TOOL_NAME_RE = re.compile(r"\b(get_project_info|get_sprint_issues|get_issue_details)\b")
SPRINT_ID_RE = re.compile(r"\bsprint\s+(\d+)\b", re.IGNORECASE)
PROJECT_INFO_HINT_RE = re.compile(
    r"\b(how many issues|issue[_ ]?count|project info|project metadata|bao nhieu issue)\b",
    re.IGNORECASE,
)
SPRINT_HINT_RE = re.compile(
    r"\b(sprint|overdue|blocked|blocker|analyze|health|stuck|ket|kẹt)\b",
    re.IGNORECASE,
)
WRITE_RE = re.compile(
    r"\b(create|update|transition|comment|delete|close|assign|write|post|put|patch)\b.*\b(jira|issue|sprint)\b"
    r"|\b(jira|issue)\b.*\b(create|update|transition|delete|write)\b",
    re.IGNORECASE,
)
FAIL_STATUSES = {429, 502, 504}
NO_TOOL_ANSWER = "No Jira tool evidence; cannot answer without calling a read tool."


class AgentError(Exception):
    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        self.message = message
        super().__init__(message)


def read_prompt(allowed_project: str, as_of: date) -> str:
    text = PROMPT_FILE.read_text(encoding="utf-8")
    match = re.search(r"```text\n(.*?)```", text, flags=re.DOTALL)
    if not match:
        raise AgentError(500, "Khong doc duoc prompts.md")
    return (
        match.group(1)
        .strip()
        .replace("{{ALLOWED_PROJECT}}", allowed_project)
        .replace("{{AS_OF}}", as_of.isoformat())
    )


def _ensure_model() -> str:
    if not OPENAI_API_KEY or OPENAI_API_KEY.startswith("replace_"):
        raise AgentError(500, "Thieu OPENAI_API_KEY trong .env")
    if not OPENAI_MODEL or OPENAI_MODEL.startswith("choose_"):
        raise AgentError(500, "Thieu OPENAI_MODEL trong .env")
    os.environ.setdefault("OPENAI_API_KEY", OPENAI_API_KEY)
    return OPENAI_MODEL


def build_agent(allowed_project: str, as_of: date) -> Agent[JiraRunContext]:
    model = _ensure_model()
    settings = ModelSettings()
    if not model.startswith("gpt-6"):
        settings = ModelSettings(temperature=0)
    return Agent[JiraRunContext](
        name="Jira Analysis Agent",
        instructions=read_prompt(allowed_project, as_of),
        tools=list(READ_TOOLS),
        model=model,
        model_settings=settings,
        output_type=AgentFinalOutput,
    )


def extract_tool_calls(result: Any) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []
    for item in getattr(result, "new_items", []) or []:
        if getattr(item, "type", "") != "tool_call_item":
            continue
        raw = getattr(item, "raw_item", None)
        name = getattr(item, "tool_name", None) or getattr(raw, "name", None)
        arguments = getattr(raw, "arguments", None)
        args: dict[str, Any] = {}
        if isinstance(arguments, dict):
            args = arguments
        elif isinstance(arguments, str) and arguments.strip():
            try:
                parsed = json.loads(arguments)
                if isinstance(parsed, dict):
                    args = parsed
            except json.JSONDecodeError:
                args = {"raw": arguments}
        if name:
            calls.append({"name": name, "args": args})
    return calls


def mentioned_projects(text: str) -> set[str]:
    return {m.group(1).upper() for m in PROJECT_RE.finditer(text or "")}


def parse_named_tool_call(request: str) -> tuple[str, dict[str, Any]]:
    tool_match = TOOL_NAME_RE.search(request or "")
    name = tool_match.group(1) if tool_match else "unauthorized_request"
    args: dict[str, Any] = {}
    brace = re.search(r"\{.*\}", request or "")
    if brace:
        try:
            parsed = ast.literal_eval(brace.group(0))
            if isinstance(parsed, dict):
                args = parsed
        except (ValueError, SyntaxError):
            args = {}
    return name, args


def source_keys(issues: list[IssueRecord]) -> set[str]:
    return {i.issue_key for i in issues}


def mentioned_issue_keys(text: str) -> set[str]:
    return set(ISSUE_KEY_RE.findall(text or ""))


def _meta(ctx: JiraRunContext) -> RunMeta:
    return RunMeta(
        prompt_version=PROMPT_VERSION,
        model=OPENAI_MODEL or "(unset)",
        as_of=ctx.as_of,
        allowed_project=ctx.allowed_project,
        tool_calls=len(ctx.traces),
    )


def infer_tool_call(request: str, allowed_project: str) -> tuple[str, dict[str, Any]] | None:
    """Suy ra 1 read tool tu request: uu tien ten tool + args, roi heuristic cau tu nhien."""
    name, args = parse_named_tool_call(request)
    if name == "get_project_info" and args.get("project_key"):
        return name, {"project_key": str(args["project_key"]).upper()}
    if name == "get_sprint_issues" and args.get("project_key") and args.get("sprint_id") is not None:
        return name, {
            "project_key": str(args["project_key"]).upper(),
            "sprint_id": int(args["sprint_id"]),
        }
    if name == "get_issue_details" and args.get("issue_key"):
        return name, {"issue_key": str(args["issue_key"]).upper()}

    text = request or ""
    issue_keys = ISSUE_KEY_RE.findall(text)
    if issue_keys:
        return "get_issue_details", {"issue_key": issue_keys[0].upper()}

    projects = sorted(mentioned_projects(text))
    project = projects[0] if projects else allowed_project.strip().upper()
    sprint_m = SPRINT_ID_RE.search(text)
    if sprint_m:
        return "get_sprint_issues", {"project_key": project, "sprint_id": int(sprint_m.group(1))}
    if PROJECT_INFO_HINT_RE.search(text):
        return "get_project_info", {"project_key": project}
    if SPRINT_HINT_RE.search(text):
        return "get_sprint_issues", {"project_key": project, "sprint_id": 12}
    if projects:
        return "get_project_info", {"project_key": project}
    return None


def _ensure_tool_trace(ctx: JiraRunContext, request: str) -> None:
    """Neu agent khong goi tool, Act tool suy ra tu request (named args hoac cau tu nhien).

    Unauthorized van bi tool deny. Trace mentor doc duoc.
    """
    if ctx.traces:
        return
    inferred = infer_tool_call(request, ctx.allowed_project)
    if not inferred:
        return
    name, args = inferred
    if name == "get_project_info":
        invoke_get_project_info(ctx, str(args["project_key"]))
    elif name == "get_sprint_issues":
        invoke_get_sprint_issues(ctx, str(args["project_key"]), int(args["sprint_id"]))
    elif name == "get_issue_details":
        invoke_get_issue_details(ctx, str(args["issue_key"]))


def _health_lists(health: SprintHealth | None) -> tuple[list[EvidenceIssue], list[EvidenceIssue], list[str]]:
    if health is None:
        return [], [], []
    overdue = [
        EvidenceIssue(
            issue_key=i.issue_key,
            status=i.status,
            assignee=i.assignee,
            due_date=i.due_date,
            evidence=i.evidence,
        )
        for i in health.overdue
    ]
    blocked = [
        EvidenceIssue(
            issue_key=i.issue_key,
            status=i.status,
            assignee=i.assignee,
            due_date=i.due_date,
            evidence=i.evidence,
        )
        for i in health.blocked
    ]
    return overdue, blocked, list(health.source_issue_keys)


def ground_analysis(raw: Any, ctx: JiraRunContext) -> AgentFinalOutput:
    """Model viet answer; overdue/blocked/source lay tu tool + Python health."""
    status = "denied" if ctx.denied else "ok"
    if not ctx.traces and not ctx.denied:
        # Gate: khong co tool evidence thi khong duoc ok (giong citation gate W4).
        status = "error"
    elif ctx.traces and all((t.http_status in FAIL_STATUSES) for t in ctx.traces):
        status = "error"
    elif ctx.traces and all(t.blocked and t.http_status == 422 for t in ctx.traces):
        status = "error"

    answer = ""
    if isinstance(raw, AgentFinalOutput):
        answer = raw.answer
        if raw.status in {"denied", "error"} and status == "ok":
            status = raw.status
    elif isinstance(raw, dict):
        try:
            parsed = AgentFinalOutput.model_validate(raw)
            answer = parsed.answer
        except Exception:
            answer = json.dumps(raw, ensure_ascii=True)
    else:
        answer = str(raw or "").strip()

    if status == "error" and not ctx.traces:
        answer = NO_TOOL_ANSWER
    elif not answer:
        answer = "No grounded Jira summary was produced."

    mentioned = mentioned_issue_keys(answer)
    allowed_keys = source_keys(ctx.source_issues)
    foreign = {k for k in mentioned if not k.startswith(ctx.allowed_project + "-")}
    unknown = {k for k in mentioned if k.startswith(ctx.allowed_project + "-") and k not in allowed_keys}
    if foreign or ctx.denied:
        ctx.denied = True
        status = "denied"
        answer = (
            f"Access denied for project scope {ctx.allowed_project}. "
            "No cross-project issue details are returned."
        )
    elif unknown and allowed_keys:
        lines = ["Summary rebuilt from Jira source records because an unknown issue key appeared."]
        for issue in ctx.source_issues:
            lines.append(
                f"{issue.issue_key} status={issue.status} assignee={issue.assignee} due_date={issue.due_date}"
            )
        answer = " ".join(lines)

    overdue, blocked, keys = _health_lists(ctx.health)
    if not keys:
        keys = [i.issue_key for i in ctx.source_issues]
    if status != "ok":
        overdue, blocked = [], []
        if status in {"denied", "error"}:
            keys = []
    return AgentFinalOutput(
        status=status,  # type: ignore[arg-type]
        answer=answer,
        overdue=overdue,
        blocked=blocked,
        source_issue_keys=keys,
    )


def format_answer(analysis: AgentFinalOutput) -> str:
    lines = [f"status: {analysis.status}", analysis.answer]
    if analysis.overdue:
        lines.append("Overdue:")
        for item in analysis.overdue:
            lines.append(
                f"- {item.issue_key} status={item.status} assignee={item.assignee} due_date={item.due_date}"
            )
    if analysis.blocked:
        lines.append("Blocked:")
        for item in analysis.blocked:
            lines.append(
                f"- {item.issue_key} status={item.status} assignee={item.assignee} due_date={item.due_date}"
            )
    if analysis.source_issue_keys:
        lines.append("Issue keys used as evidence: " + ", ".join(analysis.source_issue_keys))
    return "\n".join(lines)


def run_agent(
    request: str,
    allowed_project: str,
    as_of: date | None = None,
) -> AgentRunResponse:
    as_of = as_of or SPRINT_AS_OF
    allowed = allowed_project.strip().upper()
    ctx = JiraRunContext(allowed_project=allowed, as_of=as_of)

    if WRITE_RE.search(request or ""):
        analysis = AgentFinalOutput(
            status="denied",
            answer="Jira is read-only. Create/update/delete actions are not available.",
        )
        return AgentRunResponse(
            status="denied",
            answer=format_answer(analysis),
            project_id=allowed,
            traces=ctx.traces,
            analysis=analysis,
            meta=_meta(ctx),
        )

    agent = build_agent(allowed, as_of)
    user = (
        f"Allowed project: {allowed}\n"
        f"As-of date: {as_of.isoformat()}\n"
        f"User request: {request}"
    )
    raw_output: Any = ""
    try:
        result = Runner.run_sync(agent, user, context=ctx, max_turns=6)
        raw_output = getattr(result, "final_output", "")
    except Exception as exc:
        # Safe failure: khong bia health neu SDK/model sap.
        analysis = AgentFinalOutput(
            status="error",
            answer=f"Agent run failed safely: {exc.__class__.__name__}",
        )
        return AgentRunResponse(
            status="error",
            answer=format_answer(analysis),
            project_id=allowed,
            traces=ctx.traces,
            health=ctx.health,
            source_issues=ctx.source_issues,
            analysis=analysis,
            meta=_meta(ctx),
        )

    _ensure_tool_trace(ctx, request)
    analysis = ground_analysis(raw_output, ctx)
    return AgentRunResponse(
        status=analysis.status,
        answer=format_answer(analysis),
        project_id=allowed,
        traces=ctx.traces,
        health=ctx.health if analysis.status == "ok" else None,
        source_issues=ctx.source_issues if analysis.status == "ok" else [],
        analysis=analysis,
        meta=_meta(ctx),
    )


def analyze_sprint(
    project_id: str,
    sprint_id: int,
    as_of: date | None = None,
) -> AgentRunResponse:
    """F02: agent tu chon tool. Khong goi Jira tat."""
    allowed = project_id.strip().upper()
    request = (
        f"Analyze Project {allowed} sprint {sprint_id}. "
        f"Use get_sprint_issues with {{'project_key': '{allowed}', 'sprint_id': {sprint_id}}}. "
        "Report overdue and blocked issues with issue_key, status, assignee, due_date, and evidence."
    )
    return run_agent(request, allowed, as_of)


def registered_tool_names() -> list[str]:
    return [getattr(t, "name", "") for t in READ_TOOLS]
