"""Test ky thuat hybrid / RRF / query rewrite (Azure + DL.AI)."""

from __future__ import annotations

from query_rewrite import rewrite_query
from rrf import reciprocal_rank_fusion
from schemas import EvidenceChunk


def _hit(doc_id: str, score: float, content: str = "x") -> EvidenceChunk:
    return EvidenceChunk(
        doc_id=doc_id,
        project_id="ALPHA",
        title=doc_id,
        chunk_index=0,
        content=content,
        score=score,
        chunk_id=f"{doc_id}:0",
    )


def test_query_rewrite_expands_uat():
    q = rewrite_query("What is the UAT date?")
    assert "sign-off" in q.lower() or "UAT sign-off" in q


def test_rrf_prefers_items_in_both_lists():
    vector = [_hit("A", 0.9), _hit("B", 0.8), _hit("C", 0.7)]
    keyword = [_hit("B", 5.0), _hit("D", 4.0), _hit("A", 3.0)]
    fused = reciprocal_rank_fusion([vector, keyword], rrf_k=60, top_k=4)
    ids = [h.doc_id for h in fused]
    # A va B xuat hien o ca 2 list -> thuong dung dau
    assert ids[0] in {"A", "B"}
    assert "A" in ids and "B" in ids


def test_hybrid_retrieve_scoped_to_project():
    from retrieval import retrieve_with_trace

    hits, trace = retrieve_with_trace(
        "What is the UAT date?",
        project_id="ALPHA",
        top_k=5,
    )
    assert trace.mode == "hybrid_rrf"
    assert trace.rewritten_query  # "UAT" -> bo sung sign-off
    assert hits
    assert all(h.project_id == "ALPHA" for h in hits)
    assert len(hits) == len({(h.doc_id, h.chunk_index) for h in hits})
    assert trace.vector_doc_ids
    assert trace.keyword_doc_ids
