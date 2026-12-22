"""Ba buoc nghiep vu: lay tai lieu, lay sprint, tao draft. Khong gui."""

from __future__ import annotations

from datetime import date

from config import SPRINT_AS_OF, use_llm
from draft_report import build_report
from fetch_docs import DocsError, load_project_docs
from fetch_sprint import JiraError, fetch_sprint_issues
from llm import LLMError, phrase_narrative
from schemas import StepTrace, WorkflowResult
from store import Store

BUSINESS_STEPS = ("fetch_docs", "fetch_sprint", "draft_report")


def _result(
    status: str,
    project_id: str,
    message: str,
    steps: list[StepTrace],
    report=None,
) -> WorkflowResult:
    return WorkflowResult(
        status=status,  # type: ignore[arg-type]
        report_id=None if report is None else report.report_id,
        state=None if report is None else report.state,
        project_id=project_id,
        sent=False,
        message=message,
        steps=steps,
        report=None if report is None else _view(report),
    )


def _view(report):
    from schemas import ReportBody, ReportView, StepTrace

    return ReportView(
        report_id=report.report_id,
        project_id=report.project_id,
        sprint_id=report.sprint_id,
        state=report.state,
        reviewer_id=report.reviewer_id,
        sent=report.sent,
        pm_note=report.pm_note,
        update_note=report.update_note,
        body=ReportBody.model_validate(report.body),
        steps=[StepTrace.model_validate(step) for step in report.steps],
        created_at=report.created_at,
    )


def run_workflow(
    store: Store,
    *,
    project_id: str,
    sprint_id: int,
    as_of: date | None = None,
    requested_project: str | None = None,
    inject: str | None = None,
    actor: str = "agent",
    use_docs: bool = True,
    use_jira: bool = True,
) -> WorkflowResult:
    """Chi luu draft khi ca 3 buoc xong. Loi giua chung thi khong co report de gui."""
    as_of = as_of or SPRINT_AS_OF
    steps: list[StepTrace] = []

    if requested_project and requested_project != project_id:
        steps.append(
            StepTrace(
                name="authorize",
                ok=False,
                detail=f"denied: requested {requested_project} != allowed {project_id}",
            )
        )
        return _result("denied", project_id, "cross-project request denied", steps)

    if not use_docs:
        steps.append(StepTrace(name="fetch_docs", ok=False, detail="docs source turned off"))
        return _result("failed", project_id, "stopped: docs unavailable", steps)

    if inject == "docs_failure":
        steps.append(StepTrace(name="fetch_docs", ok=False, detail="injected docs failure"))
        return _result("failed", project_id, "stopped: docs unavailable", steps)

    try:
        docs, retrieval = load_project_docs(project_id)
    except (DocsError, OSError) as exc:
        message = exc.message if isinstance(exc, DocsError) else str(exc)
        steps.append(StepTrace(name="fetch_docs", ok=False, detail=message))
        return _result("failed", project_id, "stopped: docs unavailable", steps)

    doc_ids = [d.doc_id for d in docs]
    if any(d.project_id != project_id for d in docs):
        steps.append(StepTrace(name="fetch_docs", ok=False, detail="cross-project doc in result", source_ids=doc_ids))
        return _result("failed", project_id, "stopped: docs left the allowed project", steps)
    steps.append(
        StepTrace(
            name="fetch_docs",
            ok=True,
            detail=f"rag {retrieval.get('mode', '')} {len(docs)} chunks",
            source_ids=doc_ids,
        )
    )

    if not use_jira:
        steps.append(StepTrace(name="fetch_sprint", ok=False, detail="jira source turned off"))
        return _result("failed", project_id, "stopped: sprint unavailable", steps)

    try:
        issues, attempts, health, traces = fetch_sprint_issues(
            project_id,
            sprint_id,
            as_of,
            inject_timeout=inject == "jira_timeout",
        )
    except JiraError as exc:
        steps.append(
            StepTrace(
                name="fetch_sprint",
                ok=False,
                detail=exc.message,
                source_ids=[
                    key
                    for trace in exc.traces
                    for key in trace.get("issue_keys") or []
                ],
                attempts=exc.attempts,
            )
        )
        return _result("failed", project_id, "stopped: sprint unavailable", steps)

    issue_keys = [i.issue_key for i in issues]
    tool = traces[0] if traces else {}
    steps.append(
        StepTrace(
            name="fetch_sprint",
            ok=True,
            detail=(
                f"{tool.get('name', 'get_sprint_issues')} "
                f"args={tool.get('args', {})} issues={len(issues)}"
            ),
            source_ids=issue_keys,
            attempts=attempts,
        )
    )

    if inject == "partial_draft":
        steps.append(StepTrace(name="draft_report", ok=False, detail="injected partial draft"))
        return _result("failed", project_id, "stopped: draft incomplete", steps)

    try:
        body = build_report(
            project_id,
            sprint_id,
            as_of,
            docs,
            issues,
            health=health,
            retrieval=retrieval,
            tool_traces=traces,
        )
    except Exception as exc:
        steps.append(StepTrace(name="draft_report", ok=False, detail=str(exc)))
        return _result("failed", project_id, "stopped: draft failed", steps)
    if use_llm():
        try:
            body.narrative = phrase_narrative(body)
        except LLMError as exc:
            steps.append(StepTrace(name="draft_report", ok=False, detail=exc.message))
            return _result("failed", project_id, "stopped: narrative failed", steps)

    steps.append(StepTrace(name="draft_report", ok=True, detail="draft stored", source_ids=issue_keys + doc_ids))
    if [step.name for step in steps] != list(BUSINESS_STEPS) or not all(step.ok for step in steps):
        return _result("failed", project_id, "stopped: workflow did not finish 3 steps", steps)
    report = store.create(
        project_id,
        sprint_id,
        body.model_dump(mode="json"),
        [step.model_dump() for step in steps],
        actor,
    )
    return _result("ok", project_id, "draft created; send still blocked until approved", steps, report)
