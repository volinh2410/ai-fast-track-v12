"""Query understanding / rewrite (Azure RAG challenge #1, DL.AI query parsing).

Khong bat buoc goi LLM: mo rong synonym domain fixture de tang recall
khi user noi khac thuat ngu trong document.
"""

from __future__ import annotations

import re

# term trong cau hoi -> cum tu thuong xuat hien trong docs training
_SYNONYMS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bUAT\b", re.I), "UAT sign-off date"),
    (re.compile(r"\bsign[-\s]?off\b", re.I), "UAT sign-off date"),
    (re.compile(r"\brelease\b", re.I), "Planned release"),
    (re.compile(r"\b(owner|owns|documentation)\b", re.I), "Owner"),
    (re.compile(r"\brisk\b", re.I), "main delivery risk"),
    (re.compile(r"\b(invoice|password|contract|address)\b", re.I), ""),  # keep as-is
]


def rewrite_query(question: str) -> str:
    """Tra ve query da bo sung thuat ngu document (van giu cau goc)."""
    q = (question or "").strip()
    if not q:
        return q
    extras: list[str] = []
    for pat, phrase in _SYNONYMS:
        if not phrase:
            continue
        if pat.search(q) and phrase.lower() not in q.lower():
            extras.append(phrase)
    if not extras:
        return q
    # Dedup preserve order
    seen: set[str] = set()
    uniq: list[str] = []
    for e in extras:
        k = e.lower()
        if k not in seen:
            seen.add(k)
            uniq.append(e)
    return f"{q} | " + " | ".join(uniq)
