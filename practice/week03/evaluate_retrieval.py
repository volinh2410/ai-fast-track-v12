"""Cham Recall@5 tren data/evaluation/retrieval_gold.json.

Hit = gold doc_id xuat hien trong top-5.
Pass khi hit-rate >= 80% va khong co cross-project leak.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from config import GOLD_PATH, TOP_K, WEEK03
from search import search


def evaluate(gold_path: Path = GOLD_PATH, top_k: int = TOP_K) -> dict:
    cases = json.loads(gold_path.read_text(encoding="utf-8"))
    rows = []
    hits = 0
    cross = 0
    for case in cases:
        resp = search(case["question"], case["project_id"], top_k=top_k)
        retrieved_docs = []
        for h in resp.hits:
            if h.project_id != case["project_id"]:
                cross += 1
            if h.doc_id not in retrieved_docs:
                retrieved_docs.append(h.doc_id)
        relevant = set(case["relevant_doc_ids"])
        found = sorted(relevant & set(retrieved_docs))
        ok = len(found) > 0
        # Recall@k: |relevant ∩ retrieved| / |relevant|
        recall = len(found) / len(relevant) if relevant else 0.0
        if ok:
            hits += 1
        rows.append(
            {
                "query_id": case["query_id"],
                "project_id": case["project_id"],
                "relevant_doc_ids": case["relevant_doc_ids"],
                "retrieved_doc_ids": retrieved_docs,
                "hit": ok,
                "recall": recall,
                "expected_fact": case.get("expected_fact"),
            }
        )

    total = len(cases)
    rate = hits / total if total else 0.0
    report = {
        "total": total,
        "hits": hits,
        "recall_at_5": rate,
        "cross_project_leaks": cross,
        "pass": rate >= 0.80 and cross == 0,
        "cases": rows,
    }
    out = WEEK03 / "output" / "retrieval_eval.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"Recall@5: {hits}/{total} = {rate:.0%} (need >= 80%)")
    print(f"Cross-project leaks: {cross}")
    print(f"PASS" if report["pass"] else "FAIL")
    print(f"Wrote {out}")
    for r in rows:
        mark = "OK" if r["hit"] else "MISS"
        print(
            f"  {r['query_id']} [{mark}] relevant={r['relevant_doc_ids']} "
            f"got={r['retrieved_doc_ids']}"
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
