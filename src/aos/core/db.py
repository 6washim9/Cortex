from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

_SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    task TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'running',
    workspace TEXT NOT NULL,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    ts REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS events (
    id TEXT PRIMARY KEY,
    session_id TEXT,
    type TEXT NOT NULL,
    data TEXT NOT NULL,
    ts REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS approvals (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    tool TEXT NOT NULL,
    args TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS facts (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    subject TEXT NOT NULL,
    predicate TEXT NOT NULL,
    object TEXT NOT NULL,
    confidence REAL NOT NULL DEFAULT 0.9,
    source TEXT NOT NULL DEFAULT '',
    ts REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id);
CREATE INDEX IF NOT EXISTS idx_events_session ON events(session_id);
CREATE INDEX IF NOT EXISTS idx_approvals_session ON approvals(session_id);
CREATE INDEX IF NOT EXISTS idx_facts_ts ON facts(ts);
"""


class DB:
    """Thin, thread-safe SQLite store. Self-healing: a corrupt database is
    quarantined at open and a fresh one is created so the daemon always starts."""

    def __init__(self, path: str) -> None:
        self.path = path
        self._lock = threading.RLock()
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = self._open_or_recover()

    def _open_or_recover(self) -> sqlite3.Connection:
        try:
            conn = sqlite3.connect(self.path, check_same_thread=False)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.executescript(_SCHEMA)
            conn.commit()
            return conn
        except sqlite3.DatabaseError:
            quarantine = f"{self.path}.corrupt-{int(time.time())}"
            Path(self.path).rename(quarantine)
            conn = sqlite3.connect(self.path, check_same_thread=False)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.executescript(_SCHEMA)
            conn.commit()
            return conn

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def _execute(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        with self._lock:
            cur = self._conn.execute(sql, params)
            self._conn.commit()
            return cur

    def _rows(self, sql: str, params: tuple = ()) -> list[dict[str, Any]]:
        with self._lock:
            cur = self._conn.execute(sql, params)
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]

    # sessions
    def create_session(self, session_id: str, task: str, workspace: str) -> None:
        now = time.time()
        self._execute(
            "INSERT INTO sessions (id, task, status, workspace, created_at, updated_at) VALUES (?,?,?,?,?,?)",
            (session_id, task, "running", workspace, now, now),
        )

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        rows = self._rows("SELECT * FROM sessions WHERE id=?", (session_id,))
        return rows[0] if rows else None

    def list_sessions(self) -> list[dict[str, Any]]:
        return self._rows("SELECT * FROM sessions ORDER BY created_at DESC")

    def set_session_status(self, session_id: str, status: str) -> None:
        self._execute(
            "UPDATE sessions SET status=?, updated_at=? WHERE id=?",
            (status, time.time(), session_id),
        )

    # messages
    def add_message(self, message_id: str, session_id: str, role: str, content: str) -> None:
        self._execute(
            "INSERT INTO messages (id, session_id, role, content, ts) VALUES (?,?,?,?,?)",
            (message_id, session_id, role, content, time.time()),
        )

    def list_messages(self, session_id: str) -> list[dict[str, Any]]:
        return self._rows(
            "SELECT * FROM messages WHERE session_id=? ORDER BY ts", (session_id,)
        )

    # events
    def add_event(self, event_id: str, session_id: str | None, type: str, data: dict) -> None:
        self._execute(
            "INSERT INTO events (id, session_id, type, data, ts) VALUES (?,?,?,?,?)",
            (event_id, session_id, type, json.dumps(data), time.time()),
        )

    def list_events(self, session_id: str, limit: int = 200) -> list[dict[str, Any]]:
        rows = self._rows(
            "SELECT * FROM events WHERE session_id=? ORDER BY ts DESC LIMIT ?",
            (session_id, limit),
        )
        for row in rows:
            row["data"] = json.loads(row["data"]) if isinstance(row["data"], str) else row["data"]
        return rows

    # approvals
    def add_approval(self, approval_id: str, session_id: str, tool: str, args: dict) -> None:
        self._execute(
            "INSERT INTO approvals (id, session_id, tool, args, status, created_at) VALUES (?,?,?,?,?,?)",
            (approval_id, session_id, tool, json.dumps(args), "pending", time.time()),
        )

    def get_approval(self, approval_id: str) -> dict[str, Any] | None:
        rows = self._rows("SELECT * FROM approvals WHERE id=?", (approval_id,))
        return rows[0] if rows else None

    def list_pending_approvals(self, session_id: str | None = None) -> list[dict[str, Any]]:
        if session_id:
            return self._rows(
                "SELECT * FROM approvals WHERE status='pending' AND session_id=? ORDER BY created_at",
                (session_id,),
            )
        return self._rows("SELECT * FROM approvals WHERE status='pending' ORDER BY created_at")

    def resolve_approval(self, approval_id: str, status: str) -> None:
        self._execute(
            "UPDATE approvals SET status=? WHERE id=?",
            (status, approval_id),
        )

    # facts
    def add_fact(
        self,
        fact_id: str,
        session_id: str,
        subject: str,
        predicate: str,
        obj: str,
        confidence: float = 0.9,
        source: str = "",
    ) -> None:
        self._execute(
            "INSERT INTO facts (id, session_id, subject, predicate, object, confidence, source, ts) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (fact_id, session_id, subject, predicate, obj, confidence, source, time.time()),
        )

    def list_facts(self, limit: int = 20, session_id: str | None = None) -> list[dict[str, Any]]:
        if session_id:
            rows = self._rows(
                "SELECT * FROM facts WHERE session_id=? ORDER BY ts DESC LIMIT ?",
                (session_id, limit),
            )
        else:
            rows = self._rows("SELECT * FROM facts ORDER BY ts DESC LIMIT ?", (limit,))
        return rows
