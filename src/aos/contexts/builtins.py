from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from ..core.db import DB
from .base import ContextProvider


class TimeProvider(ContextProvider):
    name = "time"
    description = "Current date and time in UTC."

    def get(self, session_id: str | None, workspace_dir: str) -> str:
        return datetime.now(timezone.utc).isoformat()


class WorkspaceProvider(ContextProvider):
    name = "workspace"
    description = "Entries present in the session workspace."

    def get(self, session_id: str | None, workspace_dir: str) -> str:
        root = Path(workspace_dir)
        if not root.is_dir():
            return "(workspace unavailable)"
        entries = []
        try:
            for child in sorted(root.iterdir()):
                kind = "dir" if child.is_dir() else "file"
                size = child.stat().st_size if child.is_file() else None
                entries.append(f"{child.name} [{kind}{'' if size is None else f', {size}B'}]")
        except OSError as exc:
            return f"(workspace unavailable: {exc})"
        if not entries:
            return "(empty)"
        return "\n".join(entries[:20])


class MemoryProvider(ContextProvider):
    """Feeds recent facts back into the agent's context so it remembers what
    it (or earlier sessions) did — the offline stand-in for embedding recall."""

    name = "memory"
    description = "Recent facts extracted from past work."

    def __init__(self, db: DB) -> None:
        self.db = db

    def get(self, session_id: str | None, workspace_dir: str) -> str:
        facts = self.db.list_facts(limit=8)
        if not facts:
            return "(no facts stored yet)"
        lines = []
        for f in facts:
            obj = str(f["object"])[:60]
            lines.append(f"- {f['subject']} {f['predicate']} {obj} (confidence {f['confidence']:.2f})")
        return "\n".join(lines)
