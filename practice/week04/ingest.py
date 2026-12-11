"""Ingest incremental (tuan 4) — khong sua code tuan 3.

Lan 1: chunk + embed + gan chunk_id/content_hash/doc_hash.
Lan 2+:
  - doc_hash khong doi -> BO QUA ca doc (khong doc lai? van doc file de hash;
    neu muon tranh I/O: co the so mtime — o day hash noi dung cho chinh xac).
  - chunk content_hash khong doi -> GIU embedding cu, khong goi embedder.
  - chunk moi / doi -> chi embed phan do.
  - chunk cu khong con -> DELETE theo doc_id + chunk_id.

chunk_id = "{doc_id}:{content_hash[:16]}" (on dinh theo noi dung).

Chay:
  python practice/week04/ingest.py              # incremental
  python practice/week04/ingest.py --reset      # truncate + nap lai
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from config import ROOT, WEEK04
import w3_bridge

SCHEMA_INC = WEEK04 / "schema_incremental.sql"


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _chunk_id(doc_id: str, content_hash: str) -> str:
    return f"{doc_id}:{content_hash[:16]}"


def ensure_incremental_columns(conn) -> None:
    sql = SCHEMA_INC.read_text(encoding="utf-8")
    with conn.cursor() as cur:
        cur.execute(sql)
    conn.commit()


def load_manifest(manifest_path: Path) -> list[dict]:
    rows = json.loads(manifest_path.read_text(encoding="utf-8"))
    if len(rows) != 15:
        raise SystemExit(f"Expected 15 manifest entries, got {len(rows)}")
    return rows


def read_doc(root: Path, docs_dir: Path, rel_path: str) -> str:
    path = root / rel_path
    if not path.is_file():
        path = docs_dir / Path(rel_path).name
    return path.read_text(encoding="utf-8")


def fetch_existing(conn) -> dict[str, dict]:
    """doc_id -> {doc_hash, chunks: {content_hash: {chunk_id, embedding, ...}}}."""
    out: dict[str, dict] = {}
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT doc_id, chunk_id, content_hash, doc_hash, chunk_index,
                   content, embedding::text, embedding_model,
                   project_id, category, title, token_estimate, char_start, char_end
            FROM document_chunks
            """
        )
        for row in cur.fetchall():
            (
                doc_id,
                chunk_id,
                content_hash,
                doc_hash,
                chunk_index,
                content,
                emb,
                emb_model,
                project_id,
                category,
                title,
                token_estimate,
                char_start,
                char_end,
            ) = row
            slot = out.setdefault(
                doc_id, {"doc_hash": doc_hash, "by_hash": {}, "by_chunk_id": {}}
            )
            if doc_hash:
                slot["doc_hash"] = doc_hash
            # Hang W3 cu: chua co content_hash -> hash lai tu content de REUSE embedding.
            if not content_hash and content:
                content_hash = _sha256(content)
            if not chunk_id and content_hash:
                chunk_id = _chunk_id(doc_id, content_hash)
            if not doc_hash and content:
                # Uoc luong: 1 chunk/doc thi doc_hash ~= content_hash; nhieu chunk thi
                # se khong match -> doc duoc coi la can update (an toan).
                pass
            if content_hash:
                slot["by_hash"][content_hash] = {
                    "chunk_id": chunk_id,
                    "chunk_index": chunk_index,
                    "content": content,
                    "embedding": emb,
                    "embedding_model": emb_model,
                    "project_id": project_id,
                    "category": category,
                    "title": title,
                    "token_estimate": token_estimate,
                    "char_start": char_start,
                    "char_end": char_end,
                }
            if chunk_id:
                slot["by_chunk_id"][chunk_id] = content_hash
    return out


def ingest(*, reset: bool = False) -> dict:
    w3 = w3_bridge.week03()
    cfg = w3["config"]
    db = w3["db"]
    chunking = w3["chunking"]
    embeddings = w3["embeddings"]

    manifest = load_manifest(cfg.MANIFEST_PATH)
    db.init_schema()
    conn = db.connect()
    try:
        ensure_incremental_columns(conn)
        if reset:
            with conn.cursor() as cur:
                cur.execute("TRUNCATE document_chunks RESTART IDENTITY")
            conn.commit()
            existing: dict[str, dict] = {}
        else:
            existing = fetch_existing(conn)

        embedder = embeddings.get_embedder()
        stats = {
            "docs_total": len(manifest),
            "docs_skipped_unchanged": 0,
            "docs_updated": 0,
            "chunks_reused": 0,
            "chunks_embedded": 0,
            "chunks_deleted": 0,
            "embedding_backend": embedder.backend,
            "embedding_model": embedder.model_name,
        }

        for meta in manifest:
            doc_id = meta["doc_id"]
            text = read_doc(ROOT, cfg.DOCS_DIR, meta["path"])
            doc_hash = _sha256(text)
            prev = existing.get(doc_id) or {"doc_hash": None, "by_hash": {}, "by_chunk_id": {}}

            if not reset and prev.get("doc_hash") == doc_hash and prev.get("by_hash"):
                stats["docs_skipped_unchanged"] += 1
                continue

            chunks = chunking.chunk_text(
                text,
                target_tokens=cfg.CHUNK_TARGET_TOKENS,
                overlap_tokens=cfg.CHUNK_OVERLAP_TOKENS,
            )
            if not chunks:
                raise RuntimeError(f"No chunks for {doc_id}")

            prepared: list[dict] = []
            to_embed: list[str] = []
            embed_slots: list[int] = []

            for c in chunks:
                content = c["content"]
                content_hash = _sha256(content)
                cid = _chunk_id(doc_id, content_hash)
                old = prev["by_hash"].get(content_hash)
                row = {
                    "doc_id": doc_id,
                    "project_id": meta["project_id"],
                    "category": meta.get("category"),
                    "title": meta.get("title"),
                    "chunk_index": c["chunk_index"],
                    "content": content,
                    "token_estimate": c["token_estimate"],
                    "char_start": c["char_start"],
                    "char_end": c["char_end"],
                    "chunk_id": cid,
                    "content_hash": content_hash,
                    "doc_hash": doc_hash,
                    "embedding": None,
                    "embedding_model": embedder.model_name,
                }
                if old and old.get("embedding") and not reset:
                    row["embedding"] = old["embedding"]
                    row["embedding_model"] = old.get("embedding_model") or embedder.model_name
                    stats["chunks_reused"] += 1
                else:
                    embed_slots.append(len(prepared))
                    to_embed.append(content)
                prepared.append(row)

            if to_embed:
                vectors = embedder.embed(to_embed)
                for slot, vec in zip(embed_slots, vectors):
                    prepared[slot]["embedding"] = db.vector_literal(vec)
                    stats["chunks_embedded"] += 1

            keep_ids = [r["chunk_id"] for r in prepared]
            with conn.cursor() as cur:
                for r in prepared:
                    cur.execute(
                        """
                        INSERT INTO document_chunks (
                            doc_id, project_id, category, title,
                            chunk_index, content, token_estimate,
                            char_start, char_end, embedding, embedding_model,
                            chunk_id, content_hash, doc_hash
                        ) VALUES (
                            %s, %s, %s, %s,
                            %s, %s, %s,
                            %s, %s, %s::vector, %s,
                            %s, %s, %s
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
                            embedding_model = EXCLUDED.embedding_model,
                            chunk_id = EXCLUDED.chunk_id,
                            content_hash = EXCLUDED.content_hash,
                            doc_hash = EXCLUDED.doc_hash
                        """,
                        (
                            r["doc_id"],
                            r["project_id"],
                            r["category"],
                            r["title"],
                            r["chunk_index"],
                            r["content"],
                            r["token_estimate"],
                            r["char_start"],
                            r["char_end"],
                            r["embedding"],
                            r["embedding_model"],
                            r["chunk_id"],
                            r["content_hash"],
                            r["doc_hash"],
                        ),
                    )
                # Xoa chunk cu cua doc khong con sau khi sua / cat lai.
                cur.execute(
                    """
                    DELETE FROM document_chunks
                    WHERE doc_id = %s
                      AND (chunk_id IS NULL OR NOT (chunk_id = ANY(%s)))
                    """,
                    (doc_id, keep_ids),
                )
                stats["chunks_deleted"] += cur.rowcount
            conn.commit()
            stats["docs_updated"] += 1

        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(DISTINCT doc_id) FROM document_chunks")
            n_docs = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM document_chunks")
            n_chunks = cur.fetchone()[0]
            cur.execute(
                "SELECT COUNT(*) FROM document_chunks WHERE chunk_id IS NOT NULL"
            )
            n_with_id = cur.fetchone()[0]
        stats["docs_indexed"] = n_docs
        stats["chunks"] = n_chunks
        stats["chunks_with_chunk_id"] = n_with_id
    finally:
        conn.close()

    print(json.dumps(stats, indent=2))
    if stats["docs_indexed"] != 15:
        raise SystemExit(f"FAIL: expected 15 docs, got {stats['docs_indexed']}")
    print("INGEST PASS (week04 incremental)")
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Week 4 incremental document ingest")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="TRUNCATE roi nap lai toan bo (bo qua incremental)",
    )
    args = parser.parse_args()
    ingest(reset=args.reset)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"INGEST ERROR: {e}", file=sys.stderr)
        raise
