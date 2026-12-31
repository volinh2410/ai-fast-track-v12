"""Rate limit theo phut. Dem trong Postgres de moi worker dung chung mot con so."""

from __future__ import annotations

import threading
import time

import psycopg
from fastapi import HTTPException

from config import DATABASE_URL, rate_limit

WINDOW_SECONDS = 60
_INIT_LOCK = threading.Lock()
_READY = False


def _init(conn: psycopg.Connection) -> None:
    global _READY
    if _READY:
        return
    with _INIT_LOCK:
        if _READY:
            return
        # Hai worker cung tao bang luc khoi dong se loi, nen xep hang bang advisory lock.
        conn.execute("SELECT pg_advisory_xact_lock(hashtext('w7:rate-init'))")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS w7_rate_limits (
                bucket TEXT PRIMARY KEY,
                window_start BIGINT NOT NULL,
                hits INTEGER NOT NULL
            )
            """
        )
        conn.execute("DELETE FROM w7_rate_limits WHERE window_start < %s", (int(time.time()) - 86400,))
        conn.commit()
        _READY = True


def _count(bucket: str, window_start: int) -> int:
    with psycopg.connect(DATABASE_URL, connect_timeout=3) as conn:
        _init(conn)
        row = conn.execute(
            """
            INSERT INTO w7_rate_limits AS r (bucket, window_start, hits) VALUES (%s, %s, 1)
            ON CONFLICT (bucket) DO UPDATE SET
                hits = CASE WHEN r.window_start = EXCLUDED.window_start THEN r.hits + 1 ELSE 1 END,
                window_start = EXCLUDED.window_start
            RETURNING hits
            """,
            (bucket, window_start),
        ).fetchone()
    return int(row[0])


def enforce(kind: str, who: str) -> None:
    """Qua gioi han thi tra 429. DB loi thi cho qua, de su co DB khong khoa luon login."""
    limit = rate_limit(kind)
    if limit <= 0:
        return
    now = int(time.time())
    window_start = now - now % WINDOW_SECONDS
    try:
        hits = _count(f"{kind}:{who}", window_start)
    except psycopg.Error:
        return
    if hits > limit:
        raise HTTPException(
            status_code=429,
            detail="too many requests, try again later",
            headers={"Retry-After": str(window_start + WINDOW_SECONDS - now)},
        )
