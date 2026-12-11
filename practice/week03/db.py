"""Ket noi Postgres + bat extension pgvector."""

from __future__ import annotations

from pathlib import Path

import psycopg
from pgvector.psycopg import register_vector

from config import DATABASE_URL, SCHEMA_PATH


def connect(register: bool = True) -> psycopg.Connection:
    """Mo connection toi DATABASE_URL.

    register=True: tao extension vector (neu chua co) roi dang ky kieu vector
    cho psycopg (de Python hieu cot embedding).
    """
    conn = psycopg.connect(DATABASE_URL)
    if register:
        # Phai co extension truoc khi register_vector tim OID cua kieu vector.
        with conn.cursor() as cur:
            cur.execute("CREATE EXTENSION IF NOT EXISTS vector")
        conn.commit()
        register_vector(conn)
    return conn


def init_schema(conn: psycopg.Connection | None = None) -> None:
    """Chay schema.sql: tao bang document_chunks + index project_id."""
    own = conn is None
    if own:
        conn = connect(register=False)
    try:
        sql = Path(SCHEMA_PATH).read_text(encoding="utf-8")
        with conn.cursor() as cur:
            cur.execute(sql)
        conn.commit()
        register_vector(conn)
    finally:
        if own:
            conn.close()


def vector_literal(values: list[float]) -> str:
    """List float -> chuoi '[0.1,0.2,...]' de cast ::vector trong SQL."""
    return "[" + ",".join(f"{x:.8f}" for x in values) + "]"
