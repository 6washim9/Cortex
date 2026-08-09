from __future__ import annotations

import json
import os
from pathlib import Path

from .base import Tool, ToolContext

_MAX_READ_BYTES = 50 * 1024


def _resolve(workspace_dir: str, path: str) -> Path:
    root = Path(workspace_dir).resolve()
    target = (root / path).resolve()
    if not (target == root or root in target.parents):
        raise ValueError(f"path escapes workspace: {path}")
    return target


class FsList(Tool):
    name = "fs_list"
    description = "List entries in a directory inside the session workspace."
    category = "safe"
    parameters = {
        "type": "object",
        "properties": {"path": {"type": "string", "description": "Relative directory path (default '.')"}},
    }

    def run(self, ctx: ToolContext, path: str = ".") -> str:
        target = _resolve(ctx.workspace_dir, path)
        if not target.exists():
            return f"ERROR: no such directory: {path}"
        if not target.is_dir():
            return f"ERROR: not a directory: {path}"
        entries = []
        for child in sorted(target.iterdir()):
            try:
                size = child.stat().st_size if child.is_file() else None
            except OSError:
                size = None
            entries.append({"name": child.name, "type": "dir" if child.is_dir() else "file", "size": size})
        return json.dumps(entries, indent=2)


class FsRead(Tool):
    name = "fs_read"
    description = "Read a text file inside the session workspace."
    category = "safe"
    parameters = {
        "type": "object",
        "properties": {"path": {"type": "string", "description": "Relative file path"}},
        "required": ["path"],
    }

    def run(self, ctx: ToolContext, path: str) -> str:
        target = _resolve(ctx.workspace_dir, path)
        if not target.is_file():
            return f"ERROR: no such file: {path}"
        data = target.read_bytes()
        if len(data) > _MAX_READ_BYTES:
            data = data[:_MAX_READ_BYTES]
            return data.decode("utf-8", errors="replace") + "\n...[truncated]"
        return data.decode("utf-8", errors="replace")


class FsWrite(Tool):
    name = "fs_write"
    description = "Write text content to a file inside the session workspace."
    category = "risky"
    parameters = {
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Relative file path"},
            "content": {"type": "string", "description": "Text content to write"},
        },
        "required": ["path", "content"],
    }

    def run(self, ctx: ToolContext, path: str, content: str) -> str:
        target = _resolve(ctx.workspace_dir, path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return f"wrote {len(content)} bytes to {path}"


def register_builtins(registry) -> None:
    registry.register(FsList())
    registry.register(FsRead())
    registry.register(FsWrite())


def workspace_path(workspace_dir: str, path: str) -> Path:
    return _resolve(workspace_dir, path)
