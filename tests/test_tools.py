import json
from pathlib import Path

import pytest

from aos.tools.base import ToolContext
from aos.tools.builtins import register_builtins, workspace_path
from aos.tools.registry import ToolRegistry


def _ctx(workspace: Path, bus=None) -> ToolContext:
    return ToolContext("ses_test", str(workspace), bus)


def test_list_read_write_roundtrip(tmp_path):
    registry = ToolRegistry()
    register_builtins(registry)
    ws = tmp_path / "ws"
    ws.mkdir()

    out = registry.run("fs_write", _ctx(ws), {"path": "dir/hello.txt", "content": "hi there"})
    assert "wrote 8 bytes" in out

    entries = json.loads(registry.run("fs_list", _ctx(ws), {}))
    assert entries[0]["name"] == "dir"

    content = registry.run("fs_read", _ctx(ws), {"path": "dir/hello.txt"})
    assert content == "hi there"


def test_path_traversal_blocked(tmp_path):
    registry = ToolRegistry()
    register_builtins(registry)
    ws = tmp_path / "ws"
    ws.mkdir()
    outside = tmp_path / "secret.txt"
    outside.write_text("top secret")

    result = registry.run("fs_read", _ctx(ws), {"path": "../secret.txt"})
    assert "ERROR" in result
    assert "top secret" not in result


def test_workspace_path_rejects_escape(tmp_path):
    ws = tmp_path / "ws"
    ws.mkdir()
    with pytest.raises(ValueError):
        workspace_path(str(ws), "../../etc/passwd")
