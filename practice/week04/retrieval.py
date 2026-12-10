"""Classic RAG retrieval (Azure + DL.AI):

query rewrite → vector search + BM25 (cung project) → RRF → lexical rerank → top-k

Loc project_id LUON nam trong tung nganh retrieve (khong post-filter).
"""

from __future__ import annotations

from config import CANDIDATE_K, RAG_HYBRID, RAG_QUERY_REWRITE, RRF_K, TOP_K
import w3_bridge
from keyword_search import bm25_search
from query_rewrite import rewrite_query
from rerank import lexical_rerank
from rrf import reciprocal_rank_fusion
from schemas import EvidenceChunk, RetrievalTrace


def _vector_search(question: str, project_id: str, top_k: int) -> list[EvidenceChunk]:
    resp = w3_bridge.search(question, project_id, top_k=top_k)
    bad = [h for h in resp.hits if h.project_id != project_id]
    if bad:
        raise RuntimeError(f"Cross-project leak (vector): {[h.doc_id for h in bad]}")
    return [
        EvidenceChunk(
            doc_id=h.doc_id,
            project_id=h.project_id,
            title=h.title,
            chunk_index=h.chunk_index,
            content=h.content,
            score=float(h.score),
        )
        for h in resp.hits
    ]


def retrieve_with_trace(
    question: str,
    project_id: str,
    top_k: int = TOP_K,
    candidate_k: int | None = None,
    hybrid: bool | None = None,
    rewrite: bool | None = None,
) -> tuple[list[EvidenceChunk], RetrievalTrace]:
    project_id = project_id.strip().upper()
    candidate_k = candidate_k if candidate_k is not None else max(CANDIDATE_K, top_k)
    use_hybrid = RAG_HYBRID if hybrid is None else hybrid
    use_rewrite = RAG_QUERY_REWRITE if rewrite is None else rewrite

    rewritten = rewrite_query(question) if use_rewrite else question
    search_q = rewritten

    vector_hits = _vector_search(search_q, project_id, candidate_k)
    keyword_hits: list[EvidenceChunk] = []
    fused: list[EvidenceChunk]

    if use_hybrid:
        keyword_hits = bm25_search(search_q, project_id, top_k=candidate_k)
        fused = reciprocal_rank_fusion(
            [vector_hits, keyword_hits], rrf_k=RRF_K, top_k=candidate_k
        )
        mode = "hybrid_rrf"
    else:
        fused = vector_hits
        mode = "vector_only"

    reranked = lexical_rerank(question, fused)
    final = reranked[:top_k]

    bad = [h for h in final if h.project_id != project_id]
    if bad:
        raise RuntimeError(f"Cross-project leak: {[h.doc_id for h in bad]}")

    trace = RetrievalTrace(
        mode=mode,
        original_question=question,
        rewritten_query=rewritten if rewritten != question else None,
        vector_doc_ids=[h.doc_id for h in vector_hits],
        keyword_doc_ids=[h.doc_id for h in keyword_hits],
        fused_doc_ids=[h.doc_id for h in fused],
        final_doc_ids=[h.doc_id for h in final],
        candidate_k=candidate_k,
        top_k=top_k,
        rrf_k=RRF_K if use_hybrid else None,
    )
    return final, trace


def retrieve(question: str, project_id: str, top_k: int = TOP_K) -> list[EvidenceChunk]:
    """API cu — chi tra hits (test / caller don gian)."""
    hits, _ = retrieve_with_trace(question, project_id, top_k=top_k)
    return hits
