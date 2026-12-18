"""Luu report id, reviewer id, state va audit log."""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from schemas import AuditEntry, StoredReport


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class Store:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init()

    def _init(self) -> None:
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS reports (
                report_id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                sprint_id INTEGER NOT NULL,
                state TEXT NOT NULL,
                reviewer_id TEXT,
                sent INTEGER NOT NULL DEFAULT 0,
                pm_note TEXT NOT NULL DEFAULT '',
                update_note TEXT,
                body_json TEXT NOT NULL,
                steps_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS audit_log (
                audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
                report_id TEXT NOT NULL,
                action TEXT NOT NULL,
                actor TEXT NOT NULL,
                from_state TEXT,
                to_state TEXT,
                detail TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );
            """
        )
        self.conn.commit()

    def reset(self) -> None:
        self.conn.execute("DELETE FROM audit_log")
        self.conn.execute("DELETE FROM reports")
        self.conn.commit()

    def sent_count(self) -> int:
        row = self.conn.execute("SELECT COUNT(*) AS n FROM reports WHERE sent = 1").fetchone()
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
        self.conn.execute(
            """
            INSERT INTO audit_log (report_id, action, actor, from_state, to_state, detail, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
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
        self.conn.execute(
            """
            INSERT INTO reports (
                report_id, project_id, sprint_id, state, reviewer_id, sent,
                pm_note, update_note, body_json, steps_json, created_at
            ) VALUES (?, ?, ?, 'draft', NULL, 0, '', NULL, ?, ?, ?)
            """,
            (report_id, project_id, sprint_id, json.dumps(body), json.dumps(steps), created),
        )
        self.audit(report_id, "create", actor, None, "draft", "workflow completed; not sent")
        return self.get(report_id)  # type: ignore[return-value]

    def get(self, report_id: str) -> StoredReport | None:
        row = self.conn.execute("SELECT * FROM reports WHERE report_id = ?", (report_id,)).fetchone()
        if row is None:
            return None
        return StoredReport(
            report_id=row["report_id"],
            project_id=row["project_id"],
            sprint_id=row["sprint_id"],
            state=row["state"],
            reviewer_id=row["reviewer_id"],
            sent=bool(row["sent"]),
            pm_note=row["pm_note"] or "",
            update_note=row["update_note"],
            body=json.loads(row["body_json"]),
            steps=json.loads(row["steps_json"]),
            created_at=row["created_at"],
        )

    def list_audit(self, report_id: str) -> list[AuditEntry]:
        rows = self.conn.execute(
            "SELECT * FROM audit_log WHERE report_id = ? ORDER BY audit_id",
            (report_id,),
        ).fetchall()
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
        if reviewer_id is None:
            self.conn.execute(
                "UPDATE reports SET state = ? WHERE report_id = ?",
                (state, report_id),
            )
        else:
            self.conn.execute(
                "UPDATE reports SET state = ?, reviewer_id = ? WHERE report_id = ?",
                (state, reviewer_id, report_id),
            )
        self.audit(report_id, action, actor, current.state, state, detail)
        return self.get(report_id)  # type: ignore[return-value]

    def set_pm_note(self, report_id: str, note: str, actor: str) -> StoredReport:
        current = self.get(report_id)
        if current is None:
            raise KeyError(report_id)
        self.conn.execute("UPDATE reports SET pm_note = ? WHERE report_id = ?", (note, report_id))
        self.audit(report_id, "revise", actor, current.state, current.state, "pm note updated")
        return self.get(report_id)  # type: ignore[return-value]

    def mark_sent(self, report_id: str, actor: str) -> StoredReport:
        current = self.get(report_id)
        if current is None:
            raise KeyError(report_id)
        self.conn.execute("UPDATE reports SET sent = 1 WHERE report_id = ?", (report_id,))
        self.audit(report_id, "send", actor, current.state, current.state, "sent after approval")
        return self.get(report_id)  # type: ignore[return-value]

    def mark_update(self, report_id: str, actor: str, note: str) -> StoredReport:
        current = self.get(report_id)
        if current is None:
            raise KeyError(report_id)
        self.conn.execute("UPDATE reports SET update_note = ? WHERE report_id = ?", (note, report_id))
        self.audit(report_id, "update", actor, current.state, current.state, "outbound update after approval")
        return self.get(report_id)  # type: ignore[return-value]
