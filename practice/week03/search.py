"""Tim kiem theo nghia: loc project_id TRUOC, roi moi lay top-k.

Khong duoc: lay global top-5 roi moi bo project la (post-filter).
Ly do: top-5 toan project khac -> user dung mat het ket qua dung.
"""

from __future__ import annotations

from db import connect, vector_literal
from embeddings import get_embedder
from schemas import SearchHit, SearchResponse


def search(question: str, project_id: str, top_k: int = 5) -> SearchResponse:
    """Embed cau hoi -> SQL WHERE project -> ORDER BY cosine -> LIMIT k."""
    project_id = project_id.strip().upper()
    embedder = get_embedder()
    qvec = embedder.embed_one(question)
    lit = vector_literal(qvec)

    # <=> = khoang cach cosine trong pgvector
    # score = 1 - distance (cang gan 1 cang giong)
    sql = """
        SELECT
            doc_id,
            project_id,
            category,
            title,
            chunk_index,
            content,
            char_start,
            char_end,
            1 - (embedding <=> %s::vector) AS score
        FROM document_chunks
        WHERE project_id = %s
        ORDER BY embedding <=> %s::vector
        LIMIT %s
    """
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, (lit, project_id, lit, top_k))
            rows = cur.fetchall()
    finally:
        conn.close()

    hits = [
        SearchHit(
            doc_id=r[0],
            project_id=r[1],
            category=r[2],
            title=r[3],
            chunk_index=r[4],
            content=r[5],
            char_start=r[6],
            char_end=r[7],
            score=float(r[8]),
        )
        for r in rows
    ]
    # Dam bao khong lo chunk project khac (cross-project leak = fail).
    bad = [h for h in hits if h.project_id != project_id]
    if bad:
        raise RuntimeError(f"Cross-project leak: {[h.doc_id for h in bad]}")

    return SearchResponse(project_id=project_id, top_k=top_k, hits=hits)
