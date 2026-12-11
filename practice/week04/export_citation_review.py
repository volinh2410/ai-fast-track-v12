"""Xuat bang ra citation tu rag_eval.json."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from config import OUTPUT_DIR


def main() -> None:
    report = json.loads((OUTPUT_DIR / "rag_eval.json").read_text(encoding="utf-8"))
    out = OUTPUT_DIR / "citation_review.csv"
    fields = [
        "question_id",
        "type",
        "status",
        "answer_ok",
        "citation_ok",
        "citation_doc_ids",
        "expected_source_hit",
        "behavior_ok",
        "answer",
    ]
    with out.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for c in report["cases"]:
            w.writerow(
                {
                    "question_id": c["question_id"],
                    "type": c["type"],
                    "status": c["status"],
                    "answer_ok": c.get("answer_ok"),
                    "citation_ok": c.get("citation_ok"),
                    "citation_doc_ids": ";".join(c.get("citation_doc_ids") or []),
                    "expected_source_hit": c.get("expected_source_hit", ""),
                    "behavior_ok": c.get("behavior_ok"),
                    "answer": c.get("answer", ""),
                }
            )
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
