from pathlib import Path

from aos.agents.runtime import AgentRuntime
from aos.core.events import EventBus


def _make_runtime(ctx, workspace: Path, system="You are an agent.", approved=None):
    runtime = AgentRuntime(
        provider=ctx.providers.get("mock"),
        tools=ctx.tools,
        perms=ctx.perms,
        bus=ctx.bus,
        session_id="ses_test",
        workspace_dir=str(workspace),
        system=system,
        on_approval=ctx.on_approval,
    )
    return runtime


def test_read_completes_without_approval(ctx, tmp_path):
    ws = tmp_path / "ws"
    ws.mkdir()
    (ws / "notes.md").write_text("hello world")
    outcome = _make_runtime(ctx, ws).run("Please read the notes.md file")
    assert outcome.status == "completed"
    assert "hello world" in outcome.text
    assert "fs_read" in outcome.used_tools


def test_write_halts_for_approval(ctx, tmp_path):
    ws = tmp_path / "ws"
    ws.mkdir()
    outcome = _make_runtime(ctx, ws).run("Create a file called out.txt with some content")
    assert outcome.status == "awaiting_approval"
    assert outcome.approvals
    assert outcome.approvals[0].tool == "fs_write"
    assert ctx.db.list_pending_approvals("ses_test")


def test_write_completes_when_pre_approved(ctx, tmp_path):
    ws = tmp_path / "ws"
    ws.mkdir()
    outcome = _make_runtime(ctx, ws).run(
        "Create a file called out.txt with some content", approved_tools={"fs_write"}
    )
    assert outcome.status == "completed"
    assert (ws / "out.txt").exists()


def test_denied_tool_is_skipped(ctx, tmp_path):
    ws = tmp_path / "ws"
    ws.mkdir()
    ctx.perms.set_policy("fs_write", "deny")
    outcome = _make_runtime(ctx, ws).run("Create a file called out.txt")
    assert outcome.status == "completed"
    assert "denied" in outcome.text
    assert not (ws / "out.txt").exists()


def test_events_are_emitted(ctx, tmp_path):
    ws = tmp_path / "ws"
    ws.mkdir()
    seen = []
    ctx.bus.on_event(lambda ev: seen.append(ev.type))
    _make_runtime(ctx, ws).run("Please read the missing file", )
    assert "agent.step" in seen
    assert "tool.requested" in seen
