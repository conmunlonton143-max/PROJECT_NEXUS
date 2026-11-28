"""
PROJECT NEXUS — Memory Manager
Persistent multi-tier memory: short-term, long-term, error, experiment, project.
"""
from __future__ import annotations
import json
import time
import uuid
import sqlite3
from dataclasses import dataclass, field, asdict
from enum import Enum
from pathlib import Path
from typing import Optional, Any


class MemoryType(str, Enum):
    SHORT_TERM = "short_term"
    LONG_TERM = "long_term"
    ERROR = "error"
    EXPERIMENT = "experiment"
    PROJECT = "project"


@dataclass
class MemoryEntry:
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:12])
    type: str = MemoryType.SHORT_TERM
    key: str = ""
    content: str = ""
    tags: list[str] = field(default_factory=list)
    importance: float = 0.5      # 0.0 to 1.0
    created_at: float = field(default_factory=time.time)
    accessed_at: float = field(default_factory=time.time)
    access_count: int = 0
    metadata: dict = field(default_factory=dict)


class MemoryManager:
    """
    Persistent multi-tier memory system using SQLite.

    Tiers:
    - SHORT_TERM:  current task / session context (auto-expires)
    - LONG_TERM:   facts, procedures, user preferences
    - ERROR:       error records with corrections
    - EXPERIMENT:  self-improvement experiment outcomes
    - PROJECT:     architecture, file map, dev progress
    """

    DB_PATH = Path("D:/PROJECT_NEXUS/memory/nexus_memory.db")

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or self.DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn: Optional[sqlite3.Connection] = None
        self._init_db()

    # ------------------------------------------------------------------ #
    # DB Init
    # ------------------------------------------------------------------ #

    def _init_db(self):
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS memories (
                id TEXT PRIMARY KEY,
                type TEXT NOT NULL,
                key TEXT NOT NULL,
                content TEXT NOT NULL,
                tags TEXT DEFAULT '[]',
                importance REAL DEFAULT 0.5,
                created_at REAL NOT NULL,
                accessed_at REAL NOT NULL,
                access_count INTEGER DEFAULT 0,
                metadata TEXT DEFAULT '{}'
            )
        """)
        self._conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_type ON memories(type)"
        )
        self._conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_key ON memories(key)"
        )
        self._conn.commit()

    # ------------------------------------------------------------------ #
    # Store
    # ------------------------------------------------------------------ #

    def store(
        self,
        content: str,
        memory_type: str = MemoryType.LONG_TERM,
        key: str = "",
        tags: Optional[list[str]] = None,
        importance: float = 0.5,
        metadata: Optional[dict] = None,
    ) -> str:
        """Store a memory entry. Returns entry ID."""
        entry_id = str(uuid.uuid4())[:12]
        self._conn.execute(
            """INSERT OR REPLACE INTO memories
               (id, type, key, content, tags, importance, created_at, accessed_at, metadata)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                entry_id,
                memory_type,
                key or entry_id,
                content,
                json.dumps(tags or []),
                importance,
                time.time(),
                time.time(),
                json.dumps(metadata or {}),
            )
        )
        self._conn.commit()
        return entry_id

    def update(self, entry_id: str, content: str):
        self._conn.execute(
            "UPDATE memories SET content=?, accessed_at=? WHERE id=?",
            (content, time.time(), entry_id)
        )
        self._conn.commit()

    # ------------------------------------------------------------------ #
    # Retrieve
    # ------------------------------------------------------------------ #

    def get(self, entry_id: str) -> Optional[MemoryEntry]:
        cur = self._conn.execute(
            "SELECT * FROM memories WHERE id=?", (entry_id,)
        )
        row = cur.fetchone()
        if row:
            self._conn.execute(
                "UPDATE memories SET accessed_at=?, access_count=access_count+1 WHERE id=?",
                (time.time(), entry_id)
            )
            self._conn.commit()
            return self._row_to_entry(row)
        return None

    def get_by_key(self, key: str) -> Optional[MemoryEntry]:
        cur = self._conn.execute(
            "SELECT * FROM memories WHERE key=? ORDER BY created_at DESC LIMIT 1", (key,)
        )
        row = cur.fetchone()
        return self._row_to_entry(row) if row else None

    def get_by_type(
        self,
        memory_type: str,
        limit: int = 50,
        min_importance: float = 0.0,
    ) -> list[MemoryEntry]:
        cur = self._conn.execute(
            """SELECT * FROM memories WHERE type=? AND importance>=?
               ORDER BY importance DESC, accessed_at DESC LIMIT ?""",
            (memory_type, min_importance, limit)
        )
        return [self._row_to_entry(r) for r in cur.fetchall()]

    def search(self, query: str, memory_type: Optional[str] = None, limit: int = 10) -> list[MemoryEntry]:
        """Full-text search over content and key fields."""
        if memory_type:
            cur = self._conn.execute(
                """SELECT * FROM memories WHERE type=?
                   AND (content LIKE ? OR key LIKE ? OR tags LIKE ?)
                   ORDER BY importance DESC LIMIT ?""",
                (memory_type, f"%{query}%", f"%{query}%", f"%{query}%", limit)
            )
        else:
            cur = self._conn.execute(
                """SELECT * FROM memories
                   WHERE content LIKE ? OR key LIKE ? OR tags LIKE ?
                   ORDER BY importance DESC LIMIT ?""",
                (f"%{query}%", f"%{query}%", f"%{query}%", limit)
            )
        return [self._row_to_entry(r) for r in cur.fetchall()]

    def get_recent(self, limit: int = 20) -> list[MemoryEntry]:
        cur = self._conn.execute(
            "SELECT * FROM memories ORDER BY accessed_at DESC LIMIT ?", (limit,)
        )
        return [self._row_to_entry(r) for r in cur.fetchall()]

    # ------------------------------------------------------------------ #
    # Short-term memory helpers
    # ------------------------------------------------------------------ #

    def set_short_term(self, key: str, value: str):
        """Upsert a short-term memory entry by key."""
        existing = self.get_by_key(f"stm:{key}")
        if existing:
            self.update(existing.id, value)
        else:
            self.store(value, MemoryType.SHORT_TERM, key=f"stm:{key}", importance=0.3)

    def get_short_term(self, key: str) -> Optional[str]:
        entry = self.get_by_key(f"stm:{key}")
        return entry.content if entry else None

    def clear_short_term(self):
        self._conn.execute("DELETE FROM memories WHERE type=?", (MemoryType.SHORT_TERM,))
        self._conn.commit()

    # ------------------------------------------------------------------ #
    # Maintenance
    # ------------------------------------------------------------------ #

    def delete(self, entry_id: str) -> bool:
        cur = self._conn.execute("DELETE FROM memories WHERE id=?", (entry_id,))
        self._conn.commit()
        return cur.rowcount > 0

    def prune_old_short_term(self, older_than_hours: int = 24):
        cutoff = time.time() - (older_than_hours * 3600)
        self._conn.execute(
            "DELETE FROM memories WHERE type=? AND created_at<?",
            (MemoryType.SHORT_TERM, cutoff)
        )
        self._conn.commit()

    def stats(self) -> dict:
        cur = self._conn.execute(
            "SELECT type, COUNT(*) FROM memories GROUP BY type"
        )
        counts = {row[0]: row[1] for row in cur.fetchall()}
        cur2 = self._conn.execute("SELECT COUNT(*) FROM memories")
        total = cur2.fetchone()[0]
        return {"total": total, "by_type": counts}

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #

    def _row_to_entry(self, row: tuple) -> MemoryEntry:
        return MemoryEntry(
            id=row[0],
            type=row[1],
            key=row[2],
            content=row[3],
            tags=json.loads(row[4]),
            importance=row[5],
            created_at=row[6],
            accessed_at=row[7],
            access_count=row[8],
            metadata=json.loads(row[9]),
        )

    def close(self):
        if self._conn:
            self._conn.close()

    def __del__(self):
        self.close()
