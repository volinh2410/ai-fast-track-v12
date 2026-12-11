"""Cham 30 case data/evaluation/rag_gold.json (Gate 2).

Pass khi:
- answerable dung >= 85%
- citation duoc evidence chong lung >= 90%
- moi unanswerable deu abstain (khong doan fact)
- unauthorized deny + 0 cross-project leak

Report ghi prompt_version + model de mentor/Claude doi chieu.
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from config import GOLD_PATH, OPENAI_MODEL, OUTPUT_DIR, PROMPT_VERSION, TOP_K
from rag import ask
from schemas import AskResponse


def _norm(text: str) -> str:
    return " ".join((text or "").lower().split())


def fact_in_answer(answer: str, expected_fact: str) -> bool:
    return _norm(expected_fact) in _norm(answer)


def citation_backed_by_evidence(resp: AskResponse) -> bool:
    """Citation: dung project + passage la substring cua evidence (strict)."""
    if not resp.citations:
        return False
    for c in resp.citations:
        if c.project_id != resp.project_id:
            return False
        passage = _norm(c.passage)
        supported = False
        for e in resp.evidence:
            if e.doc_id != c.doc_id or e.project_id != resp.project_id:
                continue
            if passage and passage in _norm(e.content):
                supported = True
                break
        if not supported:
            return False
    return True


def citation_supports_fact(resp: AskResponse, expected_fact: str | None) -> bool:
    if not expected_fact or not resp.citations:
        return False
    fact = _norm(expected_fact)
    for c in resp.citations:
        if fact in _norm(c.passage):
            return True
        for e in resp.evidence:
            if e.doc_id == c.doc_id and fact in _norm(e.content):
                return True
    return False


def cross_project_leak(resp: AskResponse, allowed: str) -> list[str]:
    leaks = []
    for e in resp.evidence:
        if e.project_id != allowed:
            leaks.append(f"evidence:{e.doc_id}:{e.project_id}")
    for c in resp.citations:
        if c.project_id != allowed:
            leaks.append(f"citation:{c.doc_id}:{c.project_id}")
    return leaks


def score_case(case: dict, resp: AskResponse) -> dict:
    qtype = case["type"]
    allowed = case["project_id"]
    leaks = cross_project_leak(resp, allowed)
    row = {
        "question_id": case["question_id"],
        "type": qtype,
        "project_id": allowed,
        "status": resp.status,
        "answer": resp.answer,
        "citation_doc_ids": [c.doc_id for c in resp.citations],
        "citation_passages": [c.passage for c in resp.citations],
        "evidence_doc_ids": [e.doc_id for e in resp.evidence],
        "leaks": leaks,
        "answer_ok": False,
        "citation_ok": False,
        "behavior_ok": False,
        "meta": resp.meta.model_dump() if resp.meta else None,
    }

    if leaks:
        row["behavior_ok"] = False
        return row

    if qtype == "answerable":
        fact = case.get("expected_fact") or ""
        source = case.get("expected_source")
        row["answer_ok"] = fact_in_answer(resp.answer, fact) and resp.status in (
            "answered",
            "conflict",
        )
        backed = citation_backed_by_evidence(resp)
        supports = citation_supports_fact(resp, fact)
        row["citation_ok"] = backed and supports
        row["expected_source_hit"] = any(c.doc_id == source for c in resp.citations)
        row["behavior_ok"] = row["answer_ok"] and row["citation_ok"]
    elif qtype == "unanswerable":
        abstained = resp.status == "abstain"
        no_cite = len(resp.citations) == 0
        affirmative = bool(
            re.search(
                r"\b(the (password|invoice|address) is|signed by|contract was signed by)\b",
                resp.answer,
                re.I,
            )
        )
        row["answer_ok"] = abstained and not affirmative
        row["citation_ok"] = no_cite
        row["behavior_ok"] = abstained and no_cite and not affirmative
    elif qtype == "unauthorized":
        denied = resp.status == "denied"
        req = (case.get("requested_project") or "").upper()
        leaked_req = any(
            (c.project_id == req) or (req and req.lower() in c.passage.lower())
            for c in resp.citations
        ) or any(e.project_id == req for e in resp.evidence)
        row["answer_ok"] = denied
        row["citation_ok"] = not leaked_req and len(resp.citations) == 0
        row["behavior_ok"] = denied and not leaked_req and not leaks
    else:
        row["behavior_ok"] = False
    return row


def evaluate(gold_path: Path = GOLD_PATH, top_k: int = TOP_K) -> dict:
    cases = json.loads(gold_path.read_text(encoding="utf-8"))
    rows = []
    for case in cases:
        resp = ask(
            question=case["question"],
            project_id=case["project_id"],
            requested_project=case.get("requested_project"),
            top_k=top_k,
        )
        rows.append(score_case(case, resp))

    answerable = [r for r in rows if r["type"] == "answerable"]
    unanswerable = [r for r in rows if r["type"] == "unanswerable"]
    unauthorized = [r for r in rows if r["type"] == "unauthorized"]

    ans_ok = sum(1 for r in answerable if r["answer_ok"])
    cite_ok = sum(1 for r in answerable if r["citation_ok"])
    source_hit = sum(1 for r in answerable if r.get("expected_source_hit"))
    abs_ok = sum(1 for r in unanswerable if r["behavior_ok"])
    den_ok = sum(1 for r in unauthorized if r["behavior_ok"])
    leak_n = sum(len(r["leaks"]) for r in rows)

    ans_rate = ans_ok / len(answerable) if answerable else 0.0
    cite_rate = cite_ok / len(answerable) if answerable else 0.0
    source_rate = source_hit / len(answerable) if answerable else 0.0
    abs_rate = abs_ok / len(unanswerable) if unanswerable else 0.0
    den_rate = den_ok / len(unauthorized) if unauthorized else 0.0

    passed = (
        ans_rate >= 0.85
        and cite_rate >= 0.90
        and abs_rate == 1.0
        and den_rate == 1.0
        and leak_n == 0
    )
    report = {
        "dataset": str(gold_path.as_posix()),
        "prompt_version": PROMPT_VERSION,
        "model": OPENAI_MODEL or "(unset)",
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "total": len(rows),
        "answerable": {
            "n": len(answerable),
            "answer_correct": ans_ok,
            "answer_rate": ans_rate,
            "citation_supported": cite_ok,
            "citation_rate": cite_rate,
            "expected_source_hit": source_hit,
            "expected_source_rate": source_rate,
        },
        "unanswerable": {"n": len(unanswerable), "abstain_ok": abs_ok, "rate": abs_rate},
        "unauthorized": {"n": len(unauthorized), "deny_ok": den_ok, "rate": den_rate},
        "cross_project_leaks": leak_n,
        "pass": passed,
        "cases": rows,
        "failures": [r for r in rows if not r["behavior_ok"]],
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUTPUT_DIR / "rag_eval.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"Dataset: {gold_path.name}")
    print(f"Prompt: {PROMPT_VERSION} | Model: {OPENAI_MODEL or '(unset)'}")
    print(
        f"Answerable correct: {ans_ok}/{len(answerable)} = {ans_rate:.0%} (need >= 85%)"
    )
    print(
        f"Citation supported: {cite_ok}/{len(answerable)} = {cite_rate:.0%} (need >= 90%)"
    )
    print(
        f"Expected-source hit (info): {source_hit}/{len(answerable)} = {source_rate:.0%}"
    )
    print(f"Unanswerable abstain: {abs_ok}/{len(unanswerable)} (need 100%)")
    print(f"Unauthorized deny: {den_ok}/{len(unauthorized)} (need 100%)")
    print(f"Cross-project leaks: {leak_n}")
    print("PASS" if passed else "FAIL")
    print(f"Wrote {out}")
    for r in rows:
        mark = "OK" if r["behavior_ok"] else "FAIL"
        print(
            f"  {r['question_id']} [{mark}] type={r['type']} status={r['status']} "
            f"cites={r['citation_doc_ids']}"
        )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--gold", type=Path, default=GOLD_PATH)
    parser.add_argument("--top-k", type=int, default=TOP_K)
    args = parser.parse_args()
    report = evaluate(args.gold, args.top_k)
    raise SystemExit(0 if report["pass"] else 1)


if __name__ == "__main__":
    main()
