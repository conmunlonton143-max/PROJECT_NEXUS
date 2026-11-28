"""
PROJECT NEXUS — Knowledge Database
Structured storage for long-term facts, procedures, and project knowledge.
"""
from __future__ import annotations
import json
import time
import sqlite3
from pathlib import Path
from typing import Optional

DB_PATH = Path("D:/PROJECT_NEXUS/memory/knowledge.db")


class KnowledgeDatabase:
    """
    Structured knowledge store for Project Nexus.

    Stores:
    - Facts: key → value with source and confidence
    - Procedures: named step-by-step procedures the system has learned
    - Project state: file map, dependencies, module status
    """

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._init_tables()

    def _init_tables(self):
        self._conn.executescript("""
            CREATE TABLE IF NOT EXISTS facts (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                source TEXT DEFAULT '',
                confidence REAL DEFAULT 1.0,
                updated_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS procedures (
                name TEXT PRIMARY KEY,
                description TEXT NOT NULL,
                steps TEXT NOT NULL,
                success_count INTEGER DEFAULT 0,
                failure_count INTEGER DEFAULT 0,
                updated_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS project_files (
                path TEXT PRIMARY KEY,
                module TEXT DEFAULT '',
                status TEXT DEFAULT 'active',
                description TEXT DEFAULT '',
                dependencies TEXT DEFAULT '[]',
                updated_at REAL NOT NULL
            );
        """)
        self._conn.commit()
        self._seed_project_knowledge()

    def _seed_project_knowledge(self):
        """Seed initial project architecture knowledge."""
        initial_facts = {
            "project.name": "PROJECT NEXUS",
            "project.root": "D:/PROJECT_NEXUS",
            "project.model": "Qwen2.5-7B-Instruct (Q4_K_M GGUF)",
            "project.backend": "llama-cpp-python",
            "project.gpu": "NVIDIA RTX 5060 Laptop (8GB VRAM)",
            "project.python": "3.11.9",
        }
        for key, value in initial_facts.items():
            self.store_fact(key, value, source="hardware_detector")

    # ------------------------------------------------------------------ #
    # Facts
    # ------------------------------------------------------------------ #

    def store_fact(self, key: str, value: str, source: str = "", confidence: float = 1.0):
        self._conn.execute(
            """INSERT OR REPLACE INTO facts
               (key, value, source, confidence, updated_at) VALUES (?,?,?,?,?)""",
            (key, value, source, confidence, time.time())
        )
        self._conn.commit()

    def get_fact(self, key: str) -> Optional[str]:
        cur = self._conn.execute("SELECT value FROM facts WHERE key=?", (key,))
        row = cur.fetchone()
        return row[0] if row else None

    def search_facts(self, query: str) -> list[dict]:
        cur = self._conn.execute(
            "SELECT key, value, confidence FROM facts WHERE key LIKE ? OR value LIKE ? LIMIT 20",
            (f"%{query}%", f"%{query}%")
        )
        return [{"key": r[0], "value": r[1], "confidence": r[2]} for r in cur.fetchall()]

    # ------------------------------------------------------------------ #
    # Procedures
    # ------------------------------------------------------------------ #

    def store_procedure(self, name: str, description: str, steps: list[str]):
        self._conn.execute(
            """INSERT OR REPLACE INTO procedures
               (name, description, steps, updated_at) VALUES (?,?,?,?)""",
            (name, description, json.dumps(steps), time.time())
        )
        self._conn.commit()

    def get_procedure(self, name: str) -> Optional[dict]:
        cur = self._conn.execute("SELECT * FROM procedures WHERE name=?", (name,))
        row = cur.fetchone()
        if not row:
            return None
        return {
            "name": row[0], "description": row[1],
            "steps": json.loads(row[2]),
            "success": row[3], "failure": row[4],
        }

    def record_procedure_result(self, name: str, success: bool):
        col = "success_count" if success else "failure_count"
        self._conn.execute(
            f"UPDATE procedures SET {col}={col}+1, updated_at=? WHERE name=?",
            (time.time(), name)
        )
        self._conn.commit()

    # ------------------------------------------------------------------ #
    # Project files
    # ------------------------------------------------------------------ #

    def register_file(
        self, path: str, module: str = "", description: str = "",
        deps: Optional[list[str]] = None
    ):
        self._conn.execute(
            """INSERT OR REPLACE INTO project_files
               (path, module, description, dependencies, updated_at) VALUES (?,?,?,?,?)""",
            (path, module, description, json.dumps(deps or []), time.time())
        )
        self._conn.commit()

    def get_project_map(self) -> list[dict]:
        cur = self._conn.execute("SELECT path, module, status, description FROM project_files")
        return [{"path": r[0], "module": r[1], "status": r[2], "desc": r[3]}
                for r in cur.fetchall()]

    def close(self):
        if self._conn:
            self._conn.close()
