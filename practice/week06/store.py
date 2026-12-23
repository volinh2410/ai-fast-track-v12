"""Luu report, state va audit log tren Postgres."""

from __future__ import annotations

import threading
import uuid
from datetime import datetime, timezone

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Json

from config import DATABASE_URL
from schemas import AuditEntry, StoredReport


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class Store:
    def __init__(self, database_url: str | None = None):
        self.database_url = database_url or DATABASE_URL
        self._lock = threading.Lock()
        self.conn = psycopg.connect(self.database_url, row_factory=dict_row)
        self._init()

    def _init(self) -> None:
        with self._lock:
            with self.conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS w6_reports (
                        report_id TEXT PRIMARY KEY,
                        project_id TEXT NOT NULL,
                        sprint_id INTEGER NOT NULL,
                        state TEXT NOT NULL,
                        reviewer_id TEXT,
                        sent BOOLEAN NOT NULL DEFAULT FALSE,
                        pm_note TEXT NOT NULL DEFAULT '',
                        update_note TEXT,
                        body_json JSONB NOT NULL,
                        steps_json JSONB NOT NULL,
                        created_at TEXT NOT NULL
                    )
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS w6_audit_log (
                        audit_id BIGSERIAL PRIMARY KEY,
                        report_id TEXT NOT NULL,
                        action TEXT NOT NULL,
                        actor TEXT NOT NULL,
                        from_state TEXT,
                        to_state TEXT,
                        detail TEXT NOT NULL DEFAULT '',
                        created_at TEXT NOT NULL
                    )
                    """
                )
            self.conn.commit()

    def reset(self) -> None:
        with self._lock:
            with self.conn.cursor() as cur:
                cur.execute("TRUNCATE w6_audit_log, w6_reports RESTART IDENTITY")
            self.conn.commit()

    def sent_count(self) -> int:
        with self._lock:
            with self.conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) AS n FROM w6_reports WHERE sent = TRUE")
                row = cur.fetchone()
            self.conn.commit()
        return int(row["n"])

    def audit(
        self,
        report_id: str,
        action: str,
        actor: str,
        from_state: str | None,
        to_state: str | None,
        detail: str,
    ) -> None:
        with self._lock:
            with self.conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO w6_audit_log
                        (report_id, action, actor, from_state, to_state, detail, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (report_id, action, actor, from_state, to_state, detail, now()),
                )
            self.conn.commit()

    def create(
        self,
        project_id: str,
        sprint_id: int,
        body: dict,
        steps: list[dict],
        actor: str,
    ) -> StoredReport:
        report_id = uuid.uuid4().hex
        created = now()
        with self._lock:
            with self.conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO w6_reports (
                        report_id, project_id, sprint_id, state, reviewer_id, sent,
                        pm_note, update_note, body_json, steps_json, created_at
                    ) VALUES (%s, %s, %s, 'draft', NULL, FALSE, '', NULL, %s, %s, %s)
                    """,
                    (report_id, project_id, sprint_id, Json(body), Json(steps), created),
                )
            self.conn.commit()
        self.audit(report_id, "create", actor, None, "draft", "workflow completed; not sent")
        return self.get(report_id)  # type: ignore[return-value]

    def _row(self, row: dict) -> StoredReport:
        body = row["body_json"]
        steps = row["steps_json"]
        return StoredReport(
            report_id=row["report_id"],
            project_id=row["project_id"],
            sprint_id=row["sprint_id"],
            state=row["state"],
            reviewer_id=row["reviewer_id"],
            sent=bool(row["sent"]),
            pm_note=row["pm_note"] or "",
            update_note=row["update_note"],
            body=body if isinstance(body, dict) else {},
            steps=steps if isinstance(steps, list) else [],
            created_at=row["created_at"],
        )

    def list_reports(self, project_id: str) -> list[StoredReport]:
        with self._lock:
            with self.conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM w6_reports WHERE project_id = %s ORDER BY created_at DESC",
                    (project_id,),
                )
                rows = cur.fetchall()
            self.conn.commit()
        return [self._row(row) for row in rows]

    def get(self, report_id: str) -> StoredReport | None:
        with self._lock:
            with self.conn.cursor() as cur:
                cur.execute("SELECT * FROM w6_reports WHERE report_id = %s", (report_id,))
                row = cur.fetchone()
            self.conn.commit()
        if row is None:
            return None
        return self._row(row)

    def list_audit(self, report_id: str) -> list[AuditEntry]:
        with self._lock:
            with self.conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM w6_audit_log WHERE report_id = %s ORDER BY audit_id",
                    (report_id,),
                )
                rows = cur.fetchall()
            self.conn.commit()
        return [
            AuditEntry(
                audit_id=row["audit_id"],
                report_id=row["report_id"],
                action=row["action"],
                actor=row["actor"],
                from_state=row["from_state"],
                to_state=row["to_state"],
                detail=row["detail"] or "",
                created_at=row["created_at"],
            )
            for row in rows
        ]

    def set_state(
        self,
        report_id: str,
        state: str,
        *,
        actor: str,
        action: str,
        reviewer_id: str | None = None,
        detail: str = "",
    ) -> StoredReport:
        current = self.get(report_id)
        if current is None:
            raise KeyError(report_id)
        with self._lock:
            with self.conn.cursor() as cur:
                if reviewer_id is None:
                    cur.execute(
                        "UPDATE w6_reports SET state = %s WHERE report_id = %s",
                        (state, report_id),
                    )
                elif reviewer_id == "":
                    cur.execute(
                        "UPDATE w6_reports SET state = %s, reviewer_id = NULL WHERE report_id = %s",
                        (state, report_id),
                    )
                else:
                    cur.execute(
                        "UPDATE w6_reports SET state = %s, reviewer_id = %s WHERE report_id = %s",
                        (state, reviewer_id, report_id),
                    )
            self.conn.commit()
        self.audit(report_id, action, actor, current.state, state, detail)
        return self.get(report_id)  # type: ignore[return-value]

    def list_ids(self) -> set[str]:
        with self._lock:
            with self.conn.cursor() as cur:
                cur.execute("SELECT report_id FROM w6_reports")
                rows = cur.fetchall()
            self.conn.commit()
        return {row["report_id"] for row in rows}

    def delete_ids(self, report_ids: set[str]) -> None:
        if not report_ids:
            return
        ids = list(report_ids)
        with self._lock:
            with self.conn.cursor() as cur:
                cur.execute("DELETE FROM w6_audit_log WHERE report_id = ANY(%s)", (ids,))
                cur.execute("DELETE FROM w6_reports WHERE report_id = ANY(%s)", (ids,))
            self.conn.commit()

    def save_body(self, report_id: str, body: dict, actor: str) -> StoredReport:
        current = self.get(report_id)
        if current is None:
            raise KeyError(report_id)
        with self._lock:
            with self.conn.cursor() as cur:
                cur.execute(
                    "UPDATE w6_reports SET body_json = %s WHERE report_id = %s",
                    (Json(body), report_id),
                )
            self.conn.commit()
        self.audit(report_id, "revise", actor, current.state, current.state, "draft facts updated")
        return self.get(report_id)  # type: ignore[return-value]

    def set_pm_note(self, report_id: str, note: str, actor: str) -> StoredReport:
        current = self.get(report_id)
        if current is None:
            raise KeyError(report_id)
        with self._lock:
            with self.conn.cursor() as cur:
                cur.execute(
                    "UPDATE w6_reports SET pm_note = %s WHERE report_id = %s",
                    (note, report_id),
                )
            self.conn.commit()
        self.audit(report_id, "revise", actor, current.state, current.state, "pm note updated")
        return self.get(report_id)  # type: ignore[return-value]

    def mark_sent(self, report_id: str, actor: str) -> StoredReport:
        current = self.get(report_id)
        if current is None:
            raise KeyError(report_id)
        with self._lock:
            with self.conn.cursor() as cur:
                cur.execute(
                    "UPDATE w6_reports SET sent = TRUE WHERE report_id = %s",
                    (report_id,),
                )
            self.conn.commit()
        self.audit(report_id, "send", actor, current.state, current.state, "sent after approval")
        return self.get(report_id)  # type: ignore[return-value]

    def mark_update(self, report_id: str, actor: str, note: str) -> StoredReport:
        current = self.get(report_id)
        if current is None:
            raise KeyError(report_id)
        with self._lock:
            with self.conn.cursor() as cur:
                cur.execute(
                    "UPDATE w6_reports SET update_note = %s WHERE report_id = %s",
                    (note, report_id),
                )
            self.conn.commit()
        self.audit(report_id, "update", actor, current.state, current.state, "outbound update after approval")
        return self.get(report_id)  # type: ignore[return-value]
