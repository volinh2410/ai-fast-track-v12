"""Reciprocal Rank Fusion — ghep nhieu ranked list (DL.AI hybrid / Azure classic)."""

from __future__ import annotations

from schemas import EvidenceChunk


def _key(c: EvidenceChunk) -> str:
    # Dong nhat theo vi tri trong doc (vector + BM25 cung 1 chunk).
    return f"{c.doc_id}:{c.chunk_index}"


def reciprocal_rank_fusion(
    ranked_lists: list[list[EvidenceChunk]],
    rrf_k: int = 60,
    top_k: int = 10,
) -> list[EvidenceChunk]:
    """score(d) = sum 1/(rrf_k + rank). Rank bat dau tu 1."""
    scores: dict[str, float] = {}
    best: dict[str, EvidenceChunk] = {}
    channels: dict[str, list[str]] = {}

    for list_i, hits in enumerate(ranked_lists):
        channel = f"list{list_i}"
        for rank, hit in enumerate(hits, start=1):
            k = _key(hit)
            scores[k] = scores.get(k, 0.0) + 1.0 / (rrf_k + rank)
            channels.setdefault(k, [])
            if channel not in channels[k]:
                channels[k].append(channel)
            prev = best.get(k)
            if prev is None or hit.score > prev.score:
                best[k] = hit

    ordered = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    out: list[EvidenceChunk] = []
    for k, rrf_score in ordered[:top_k]:
        hit = best[k]
        out.append(hit.model_copy(update={"score": float(rrf_score)}))
    return out
