"""Keyword / BM25 retrieval trong dung project (DL.AI Module 2).

Loc project_id TRUOC khi cham diem — khong post-filter.
"""

from __future__ import annotations

import math
import re
from collections import Counter

import w3_bridge
from schemas import EvidenceChunk

_TOKEN = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)?", re.I)


def tokenize(text: str) -> list[str]:
    return [t.lower() for t in _TOKEN.findall(text or "")]


def _load_project_chunks(project_id: str) -> list[EvidenceChunk]:
    """Doc moi chunk cua project tu DB (corpus nho — OK cho kit)."""
    w3 = w3_bridge.week03()
    db = w3["db"]
    conn = db.connect()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT doc_id, project_id, title, chunk_index, content,
                       chunk_id, content_hash
                FROM document_chunks
                WHERE project_id = %s
                """,
                (project_id,),
            )
            rows = cur.fetchall()
    finally:
        conn.close()
    out: list[EvidenceChunk] = []
    for r in rows:
        out.append(
            EvidenceChunk(
                doc_id=r[0],
                project_id=r[1],
                title=r[2],
                chunk_index=int(r[3]),
                content=r[4],
                score=0.0,
                chunk_id=r[5],
                content_hash=r[6],
            )
        )
    return out


def bm25_search(
    question: str,
    project_id: str,
    top_k: int = 10,
    k1: float = 1.5,
    b: float = 0.75,
) -> list[EvidenceChunk]:
    """BM25Okapi tren chunk da loc project."""
    project_id = project_id.strip().upper()
    docs = _load_project_chunks(project_id)
    if not docs:
        return []
    q_tokens = tokenize(question)
    if not q_tokens:
        return []

    tokenized = [tokenize(d.content) for d in docs]
    N = len(docs)
    avgdl = sum(len(t) for t in tokenized) / max(N, 1)
    df: Counter[str] = Counter()
    for toks in tokenized:
        df.update(set(toks))

    scored: list[tuple[float, EvidenceChunk]] = []
    for doc, toks in zip(docs, tokenized):
        if not toks:
            continue
        tf = Counter(toks)
        score = 0.0
        dl = len(toks)
        for term in q_tokens:
            if term not in tf:
                continue
            n_q = df.get(term, 0)
            idf = math.log(1 + (N - n_q + 0.5) / (n_q + 0.5))
            freq = tf[term]
            denom = freq + k1 * (1 - b + b * dl / avgdl)
            score += idf * (freq * (k1 + 1)) / denom
        if score > 0:
            scored.append((score, doc))

    scored.sort(key=lambda x: x[0], reverse=True)
    out: list[EvidenceChunk] = []
    for score, doc in scored[:top_k]:
        out.append(
            doc.model_copy(update={"score": float(score)})
        )
    bad = [h for h in out if h.project_id != project_id]
    if bad:
        raise RuntimeError(f"Cross-project leak (keyword): {[h.doc_id for h in bad]}")
    return out
