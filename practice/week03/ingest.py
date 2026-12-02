"""Nap 15 tai lieu tu data/documents + manifest.json vao pgvector.

Buoc: schema -> embed offline -> INSERT (khong giu connection DB luc tai model).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from chunking import chunk_text
from config import (
    CHUNK_OVERLAP_TOKENS,
    CHUNK_TARGET_TOKENS,
    DOCS_DIR,
    MANIFEST_PATH,
    ROOT,
)
from db import connect, init_schema, vector_literal
from embeddings import get_embedder


def load_manifest() -> list[dict]:
    """Doc manifest; bat buoc dung 15 entry."""
    rows = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    if len(rows) != 15:
        raise SystemExit(f"Expected 15 manifest entries, got {len(rows)}")
    return rows


def read_doc(rel_path: str) -> str:
    """Doc file theo path trong manifest (tinh tu root kit)."""
    path = ROOT / rel_path
    if not path.is_file():
        path = DOCS_DIR / Path(rel_path).name
    return path.read_text(encoding="utf-8")


def prepare_rows(manifest: list[dict], embedder) -> list[tuple]:
    """Voi moi doc: cat chunk -> embed -> gom thanh row de INSERT."""
    rows: list[tuple] = []
    for meta in manifest:
        text = read_doc(meta["path"])
        chunks = chunk_text(
            text,
            target_tokens=CHUNK_TARGET_TOKENS,
            overlap_tokens=CHUNK_OVERLAP_TOKENS,
        )
        if not chunks:
            raise RuntimeError(f"No chunks for {meta['doc_id']}")
        vectors = embedder.embed([c["content"] for c in chunks])
        for c, vec in zip(chunks, vectors):
            rows.append(
                (
                    meta["doc_id"],
                    meta["project_id"],
                    meta.get("category"),
                    meta.get("title"),
                    c["chunk_index"],
                    c["content"],
                    c["token_estimate"],
                    c["char_start"],
                    c["char_end"],
                    vector_literal(vec),
                    embedder.model_name,
                )
            )
    return rows


def ingest(reset: bool = True) -> dict:
    """Pipeline nap du lieu. reset=True thi TRUNCATE bang truoc khi insert."""
    manifest = load_manifest()
    # 1) Tao bang / extension (connection ngan)
    init_schema()
    # 2) Embed o ngoai DB (co the tai model lau)
    embedder = get_embedder()
    rows = prepare_rows(manifest, embedder)
    # 3) Ghi DB nhanh
    conn = connect()
    try:
        with conn.cursor() as cur:
            if reset:
                cur.execute("TRUNCATE document_chunks RESTART IDENTITY")
            for row in rows:
                cur.execute(
                    """
                    INSERT INTO document_chunks (
                        doc_id, project_id, category, title,
                        chunk_index, content, token_estimate,
                        char_start, char_end, embedding, embedding_model
                    ) VALUES (
                        %s, %s, %s, %s,
                        %s, %s, %s,
                        %s, %s, %s::vector, %s
                    )
                    ON CONFLICT (doc_id, chunk_index) DO UPDATE SET
                        project_id = EXCLUDED.project_id,
                        category = EXCLUDED.category,
                        title = EXCLUDED.title,
                        content = EXCLUDED.content,
                        token_estimate = EXCLUDED.token_estimate,
                        char_start = EXCLUDED.char_start,
                        char_end = EXCLUDED.char_end,
                        embedding = EXCLUDED.embedding,
                        embedding_model = EXCLUDED.embedding_model
                    """,
                    row,
                )
            cur.execute("SELECT COUNT(DISTINCT doc_id) FROM document_chunks")
            n_docs = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM document_chunks")
            n_chunks = cur.fetchone()[0]
        conn.commit()
    finally:
        conn.close()

    summary = {
        "docs_indexed": n_docs,
        "chunks": n_chunks,
        "embedding_backend": embedder.backend,
        "embedding_model": embedder.model_name,
    }
    print(json.dumps(summary, indent=2))
    if n_docs != 15:
        raise SystemExit(f"FAIL: expected 15 docs, got {n_docs}")
    print("INGEST PASS")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Week 3 document ingest")
    parser.add_argument(
        "--no-reset",
        action="store_true",
        help="Khong TRUNCATE truoc khi insert",
    )
    args = parser.parse_args()
    ingest(reset=not args.no_reset)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"INGEST ERROR: {e}", file=sys.stderr)
        raise
