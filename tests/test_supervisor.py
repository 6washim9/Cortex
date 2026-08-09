from pathlib import Path

from aos.core.ids import new_session_id


def test_supervisor_full_pipeline_offline(ctx, aos_home):
    sid = new_session_id()
    ws = Path(aos_home) / "workspaces" / sid
    ws.mkdir(parents=True)
    ctx.db.create_session(sid, "Create a file called report.txt with a summary", str(ws))

    outcome = ctx.supervisor.run(sid, "Create a file called report.txt with a summary", str(ws), approved_tools={"fs_write"})

    assert outcome.status == "completed"
    assert "Plan:" in outcome.plan
    assert outcome.summary
    assert (ws / "report.txt").exists()
    ctx.db.set_session_status(sid, outcome.status)
    assert ctx.db.get_session(sid)["status"] == "completed"


def test_supervisor_blocks_on_unapproved_write(ctx, aos_home):
    sid = new_session_id()
    ws = Path(aos_home) / "workspaces" / sid
    ws.mkdir(parents=True)
    ctx.db.create_session(sid, "Create a file called report.txt", str(ws))

    outcome = ctx.supervisor.run(sid, "Create a file called report.txt", str(ws))

    assert outcome.status == "awaiting_approval"
    assert not (ws / "report.txt").exists()
    assert ctx.db.list_pending_approvals(sid)
