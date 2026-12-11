"""Semantic-ish rerank nhe (Azure semantic ranking idea, khong can model them).

Boost chunk neu trung token quan trong cua cau hoi (date, UAT, owner, risk...).
"""

from __future__ import annotations

import re

from keyword_search import tokenize
from schemas import EvidenceChunk

_DATE = re.compile(r"\b20\d{2}-\d{2}-\d{2}\b")
_IMPORTANT = ("uat", "sign", "off", "release", "owner", "risk", "planned", "delivery")


def lexical_rerank(question: str, hits: list[EvidenceChunk]) -> list[EvidenceChunk]:
    q_tokens = set(tokenize(question))
    q_dates = set(_DATE.findall(question))
    scored: list[tuple[float, EvidenceChunk]] = []
    for h in hits:
        body = h.content.lower()
        body_tokens = set(tokenize(h.content))
        overlap = len(q_tokens & body_tokens)
        important_hits = sum(1 for t in _IMPORTANT if t in q_tokens and t in body_tokens)
        date_bonus = 0.0
        for d in q_dates:
            if d in h.content:
                date_bonus += 0.5
        # Giữ RRF score lam nen, cong lexical boost.
        new_score = float(h.score) + 0.02 * overlap + 0.05 * important_hits + date_bonus
        scored.append((new_score, h.model_copy(update={"score": new_score})))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [h for _, h in scored]
