from aos.contexts.composer import compose_state
from aos.contexts.builtins import MemoryProvider, TimeProvider, WorkspaceProvider


def test_compose_state_includes_blocks(ctx, tmp_path):
    ws = tmp_path / "ws"
    ws.mkdir()
    (ws / "a.txt").write_text("hi")
    providers = [TimeProvider(), WorkspaceProvider(), MemoryProvider(ctx.db)]
    state = compose_state(providers, "ses_1", str(ws))

    assert "[time]" in state
    assert "[workspace]" in state
    assert "a.txt [file, 2B]" in state
    assert "[memory]" in state
    assert "(no facts stored yet)" in state


def test_compose_state_empty_without_providers():
    assert compose_state([], "ses_1", "/tmp") == ""


def test_memory_provider_returns_recent_facts(ctx):
    ctx.db.add_fact("f1", "ses_1", "agent", "wrote_file", "report.txt", 0.95, "fs_write")
    text = MemoryProvider(ctx.db).get("ses_2", "/tmp")
    assert "agent wrote_file report.txt" in text
    assert "0.95" in text


def test_broken_provider_is_honest(ctx):
    class Broken:
        name = "broken"

        def get(self, session_id, workspace_dir):
            raise RuntimeError("boom")

    state = compose_state([Broken()], "ses_1", "/tmp")
    assert "unavailable" in state
    assert "boom" in state
