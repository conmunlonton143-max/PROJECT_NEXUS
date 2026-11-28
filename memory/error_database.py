"""
PROJECT NEXUS — Error Database
Persistent SQLite + JSON-compatible error database for Self-Diagnosis Engine.
"""
from __future__ import annotations
import json
import sqlite3
import time
from pathlib import Path
from typing import Optional


class ErrorDatabase:
    """Lightweight SQLite store for diagnosed AI errors and corrections."""

    DB_PATH = Path("D:/PROJECT_NEXUS/memory/error_database.db")

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or self.DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS error_records (
                id TEXT PRIMARY KEY,
                timestamp REAL NOT NULL,
                task TEXT NOT NULL,
                response TEXT NOT NULL,
                error_category TEXT NOT NULL,
                error_description TEXT NOT NULL,
                root_cause TEXT DEFAULT '',
                correction_proposal TEXT DEFAULT '',
                test_case TEXT DEFAULT '',
                was_corrected INTEGER DEFAULT 0,
                severity INTEGER DEFAULT 1
            )
        """)
        self._conn.commit()

    def add_record(self, record: dict):
        self._conn.execute(
            """INSERT OR REPLACE INTO error_records
               (id, timestamp, task, response, error_category, error_description,
                root_cause, correction_proposal, test_case, was_corrected, severity)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                record["id"],
                record.get("timestamp", time.time()),
                record.get("task", ""),
                record.get("response", ""),
                record.get("error_category", "unknown"),
                record.get("error_description", ""),
                record.get("root_cause", ""),
                record.get("correction_proposal", ""),
                record.get("test_case", ""),
                1 if record.get("was_corrected") else 0,
                record.get("severity", 1),
            ),
        )
        self._conn.commit()

    def list_records(self, category: Optional[str] = None, limit: int = 100) -> list[dict]:
        if category:
            cur = self._conn.execute(
                "SELECT * FROM error_records WHERE error_category=? ORDER BY timestamp DESC LIMIT ?",
                (category, limit),
            )
        else:
            cur = self._conn.execute(
                "SELECT * FROM error_records ORDER BY timestamp DESC LIMIT ?",
                (limit,),
            )
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]

    def stats(self) -> dict:
        cur = self._conn.execute(
            "SELECT error_category, COUNT(*) FROM error_records GROUP BY error_category"
        )
        by_cat = {r[0]: r[1] for r in cur.fetchall()}
        total = sum(by_cat.values())
        return {"total": total, "by_category": by_cat}

    def close(self):
        if self._conn:
            self._conn.close()
