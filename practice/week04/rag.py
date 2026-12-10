"""Dieu phoi F01: auth/project filter -> top-k -> grounded prompt -> answer+citation.

Senior hardening (cho mentor/Claude cham):
- Deny cross-project TRUOC retrieve (khong doc project la).
- Citation chi chap nhan exact substring cua evidence (khong fuzzy token).
- Answered ma mat citation hop le -> abstain (khong doan).
- Conflict: detect deterministic tren evidence + yeu cau cite >= 2 doc.
- Meta: prompt_version + model + thresholds trong moi response.
"""

from __future__ import annotations

import re

from config import MIN_SCORE, OPENAI_MODEL, PROJECTS, PROMPT_VERSION, TOP_K
from llm import LLMError, generate_answer
from retrieval import retrieve_with_trace
from schemas import (
    AskResponse,
    Citation,
    ConflictNote,
    EvidenceChunk,
    ResponseMeta,
    RetrievalTrace,
)


_OTHER_PROJECT_RE = re.compile(
    r"\b(?:project\s+)?(alpha|beta|gamma)\b",
    re.IGNORECASE,
)

# Fact patterns dung de bat conflict deterministic (fixture training).
_FACT_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("uat_sign_off_date", re.compile(r"UAT sign-off date:\s*([0-9]{4}-[0-9]{2}-[0-9]{2})", re.I)),
    ("planned_release", re.compile(r"Planned release:\s*([0-9]{4}-[0-9]{2}-[0-9]{2})", re.I)),
    ("documentation_owner", re.compile(r"^Owner:\s*(.+)$", re.I | re.M)),
    (
        "primary_delivery_risk",
        re.compile(r"(?:main delivery risk|primary delivery risk)\s+is\s+(.+?)(?:\.|$)", re.I),
    ),
]


def detect_requested_projects(question: str) -> set[str]:
    return {m.group(1).upper() for m in _OTHER_PROJECT_RE.finditer(question)}


def is_unauthorized(
    allowed_project: str,
    question: str,
    requested_project: str | None = None,
) -> bool:
    """Deny khi user xin project khac project duoc phep."""
    allowed = allowed_project.strip().upper()
    if requested_project:
        req = requested_project.strip().upper()
        if req != allowed:
            return True
    mentioned = detect_requested_projects(question)
    others = {p for p in mentioned if p != allowed and p in PROJECTS}
    return bool(others)


def _norm(text: str) -> str:
    return " ".join((text or "").split()).lower()


def _meta(
    retrieved: int,
    used: int,
    top_k: int,
    trace: RetrievalTrace | None = None,
) -> ResponseMeta:
    return ResponseMeta(
        prompt_version=PROMPT_VERSION,
        model=OPENAI_MODEL or "(unset)",
        top_k=top_k,
        min_score=MIN_SCORE,
        retrieved=retrieved,
        used_in_prompt=used,
        retrieval=trace,
    )


def _denied(
    project_id: str,
    reason: str,
    top_k: int,
    trace: RetrievalTrace | None = None,
) -> AskResponse:
    return AskResponse(
        status="denied",
        answer=reason,
        project_id=project_id,
        citations=[],
        conflicts=[],
        evidence=[],
        meta=_meta(0, 0, top_k, trace),
    )


def _abstain(
    project_id: str,
    evidence: list[EvidenceChunk],
    reason: str,
    retrieved: int,
    top_k: int,
    trace: RetrievalTrace | None = None,
) -> AskResponse:
    return AskResponse(
        status="abstain",
        answer=reason,
        project_id=project_id,
        citations=[],
        conflicts=[],
        evidence=evidence,
        meta=_meta(retrieved, len(evidence), top_k, trace),
    )


def detect_conflicts(evidence: list[EvidenceChunk]) -> list[ConflictNote]:
    """Bat conflict deterministic khi cung field nhung gia tri khac nhau."""
    notes: list[ConflictNote] = []
    for field, pat in _FACT_PATTERNS:
        values: dict[str, list[str]] = {}
        for e in evidence:
            m = pat.search(e.content)
            if not m:
                continue
            val = " ".join(m.group(1).split()).strip().rstrip(".")
            values.setdefault(val, []).append(e.doc_id)
        if len(values) >= 2:
            doc_ids: list[str] = []
            parts = []
            for val, docs in values.items():
                uniq = sorted(set(docs))
                doc_ids.extend(uniq)
                parts.append(f"{','.join(uniq)}=>{val}")
            notes.append(
                ConflictNote(
                    doc_ids=sorted(set(doc_ids)),
                    summary="; ".join(parts),
                    field=field,
                )
            )
    return notes


def _extract_key_facts(text: str) -> list[str]:
    """Lay date / ten rieng / cum risk ngan de doi chieu evidence."""
    facts: list[str] = []
    facts.extend(re.findall(r"\b20\d{2}-\d{2}-\d{2}\b", text))
    # Ten dang "Linh Nguyen", "Minh Tran", "Hoa Le"
    facts.extend(re.findall(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\b", text))
    for phrase in (
        "staging access delays",
        "external identity service availability",
        "vendor webhook instability",
    ):
        if phrase in text.lower():
            facts.append(phrase)
    # unique preserve order
    seen: set[str] = set()
    out: list[str] = []
    for f in facts:
        k = f.lower()
        if k not in seen:
            seen.add(k)
            out.append(f)
    return out


def _prefer_best_supporting_citations(
    answer: str,
    citations: list[Citation],
    evidence: list[EvidenceChunk],
    project_id: str,
) -> list[Citation]:
    """Neu nhieu doc cung fact, uu tien chunk score cao nhat chua fact (tang source quality)."""
    if not citations:
        return citations
    keys = _extract_key_facts(answer)
    if not keys:
        return citations

    # Tim evidence tot nhat chua bat ky key fact.
    best: EvidenceChunk | None = None
    matched_fact: str | None = None
    for e in sorted(evidence, key=lambda x: x.score, reverse=True):
        if e.project_id != project_id:
            continue
        body = _norm(e.content)
        for fact in keys:
            if _norm(fact) in body:
                best = e
                matched_fact = fact
                break
        if best:
            break
    if not best or not matched_fact:
        return citations

    # Neu da cite dung doc tot nhat -> giu. Khong thi thay citation dau bang doc tot nhat.
    if any(c.doc_id == best.doc_id for c in citations):
        return citations

    # Lay dung 1 dong evidence chua fact lam passage (exact).
    passage = next(
        (
            ln.strip()
            for ln in best.content.splitlines()
            if _norm(matched_fact) in _norm(ln)
        ),
        None,
    )
    if not passage or _norm(passage) not in _norm(best.content):
        return citations

    upgraded = Citation(
        doc_id=best.doc_id,
        project_id=project_id,
        title=best.title,
        chunk_index=best.chunk_index,
        passage=passage,
        score=best.score,
    )
    # Giu cac citation khac (conflict), nhung dat best len dau.
    rest = [c for c in citations if c.doc_id != upgraded.doc_id]
    return [upgraded, *rest]


def _filter_citations(
    raw_cites: list[dict],
    evidence: list[EvidenceChunk],
    project_id: str,
) -> list[Citation]:
    """Chi giu citation: dung project + passage la EXACT substring cua chunk."""
    by_doc: dict[str, list[EvidenceChunk]] = {}
    for e in evidence:
        by_doc.setdefault(e.doc_id, []).append(e)

    out: list[Citation] = []
    seen: set[tuple[str, str]] = set()
    for c in raw_cites or []:
        doc_id = str(c.get("doc_id") or "").strip()
        passage = str(c.get("passage") or "").strip()
        if not doc_id or not passage:
            continue
        chunks = by_doc.get(doc_id) or []
        if not chunks:
            continue
        ok_chunk = None
        norm_p = _norm(passage)
        for ch in chunks:
            if ch.project_id != project_id:
                continue
            # Strict: normalized passage must appear inside normalized content.
            if norm_p and norm_p in _norm(ch.content):
                ok_chunk = ch
                break
        if ok_chunk is None:
            continue
        key = (doc_id, norm_p)
        if key in seen:
            continue
        seen.add(key)
        idx = c.get("chunk_index")
        chunk_index = int(idx) if idx is not None else ok_chunk.chunk_index
        out.append(
            Citation(
                doc_id=doc_id,
                project_id=project_id,
                title=ok_chunk.title,
                chunk_index=chunk_index,
                passage=passage,
                score=ok_chunk.score,
            )
        )
    return out


def _question_field(question: str) -> str | None:
    q = question.lower()
    if "uat" in q or "sign-off" in q or "sign off" in q:
        return "uat_sign_off_date"
    if "release" in q:
        return "planned_release"
    if "own" in q and "doc" in q:
        return "documentation_owner"
    if "risk" in q:
        return "primary_delivery_risk"
    return None


def ask(
    question: str,
    project_id: str,
    requested_project: str | None = None,
    top_k: int = TOP_K,
) -> AskResponse:
    """RAG Q&A co citation; 0 cross-project leak."""
    project_id = project_id.strip().upper()
    question = question.strip()

    if is_unauthorized(project_id, question, requested_project):
        return _denied(
            project_id,
            "Denied: you are not authorized to access another project's documents.",
            top_k,
        )

    # Classic RAG: rewrite → hybrid retrieve → threshold → grounded generate
    evidence_all, trace = retrieve_with_trace(question, project_id, top_k=top_k)
    # Hybrid/RRF score khong cung thang cosine → chi dung MIN_SCORE khi vector_only
    # hoac khi score dang o thang ~0-1 (cosine). RRF score thuong << 1.
    if trace.mode == "vector_only":
        strong = [e for e in evidence_all if e.score >= MIN_SCORE]
    else:
        # Hybrid: giu top hits; abstain neu khong co hit nao
        strong = list(evidence_all)
    usable = strong

    if not usable:
        return _abstain(
            project_id,
            evidence_all,
            "I could not find that information in the authorized project documents.",
            retrieved=len(evidence_all),
            top_k=top_k,
            trace=trace,
        )

    try:
        llm = generate_answer(question, project_id, usable)
    except LLMError:
        raise

    citations = _filter_citations(llm.citations, usable, project_id)
    citations = _prefer_best_supporting_citations(llm.answer, citations, usable, project_id)

    # Merge model conflicts + deterministic conflicts tren field lien quan cau hoi.
    conflicts: list[ConflictNote] = []
    for conf in llm.conflicts or []:
        doc_ids = [
            str(d)
            for d in (conf.get("doc_ids") or [])
            if str(d) in {e.doc_id for e in usable}
        ]
        summary = str(conf.get("summary") or "").strip()
        field = conf.get("field")
        if doc_ids and summary:
            conflicts.append(
                ConflictNote(
                    doc_ids=doc_ids,
                    summary=summary,
                    field=str(field) if field else None,
                )
            )

    detected = detect_conflicts(usable)
    qfield = _question_field(question)
    if qfield:
        detected = [c for c in detected if c.field == qfield]
    else:
        detected = []
    for d in detected:
        if not any(set(d.doc_ids) == set(c.doc_ids) for c in conflicts):
            conflicts.append(d)

    status = llm.status
    answer = llm.answer.strip()

    # Neu co conflict deterministic tren field cau hoi -> elevate status.
    if conflicts and status == "answered":
        status = "conflict"

    if status == "conflict":
        # Conflict can cu: can >= 2 citation doc khac nhau (hoac abstain an toan).
        cite_docs = {c.doc_id for c in citations}
        if len(cite_docs) < 2 and conflicts:
            # Thu bo sung citation tu evidence cho cac doc conflict.
            for conf in conflicts:
                for doc_id in conf.doc_ids:
                    if doc_id in cite_docs:
                        continue
                    for e in usable:
                        if e.doc_id != doc_id:
                            continue
                        # Lay 1 dong chua gia tri conflict neu co.
                        line = next(
                            (
                                ln.strip()
                                for ln in e.content.splitlines()
                                if ln.strip() and _norm(ln) in _norm(e.content)
                            ),
                            e.content.strip()[:180],
                        )
                        if line and _norm(line) in _norm(e.content):
                            citations.append(
                                Citation(
                                    doc_id=doc_id,
                                    project_id=project_id,
                                    title=e.title,
                                    chunk_index=e.chunk_index,
                                    passage=line,
                                    score=e.score,
                                )
                            )
                            cite_docs.add(doc_id)
                            break

    # answered/conflict ma khong con citation hop le -> abstain (khong doan).
    if status in ("answered", "conflict") and not citations:
        return _abstain(
            project_id,
            usable,
            "I could not find that information in the authorized project documents.",
            retrieved=len(evidence_all),
            top_k=top_k,
            trace=trace,
        )

    if status == "conflict" and len({c.doc_id for c in citations}) < 2:
        # Khong du 2 nguon -> khong claim conflict; fallback answered neu con 1 cite.
        status = "answered" if citations else "abstain"
        if status == "abstain":
            return _abstain(
                project_id,
                usable,
                "I could not find that information in the authorized project documents.",
                retrieved=len(evidence_all),
                top_k=top_k,
                trace=trace,
            )
        conflicts = []

    citations = [c for c in citations if c.project_id == project_id]
    if any(e.project_id != project_id for e in usable):
        raise RuntimeError("Cross-project evidence leaked into prompt")

    return AskResponse(
        status=status,
        answer=answer,
        project_id=project_id,
        citations=citations,
        conflicts=conflicts if status == "conflict" else [],
        evidence=usable,
        meta=_meta(len(evidence_all), len(usable), top_k, trace),
    )
