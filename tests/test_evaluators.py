from pathlib import Path

from aos.agents.evaluator import FactExtractor, run_evaluators
from aos.core.ids import new_session_id


def test_fact_extractor_parses_write_and_read(ctx):
    from aos.agents.runtime import RunOutcome

    extractor = FactExtractor()

    write_outcome = RunOutcome(
        "completed", "done",
        tool_calls_made=[{"name": "fs_write", "args": {"path": "report.txt", "content": "x"}}],
    )
    write_facts = extractor.run("ses_x", "write", write_outcome)
    assert [(f.predicate, f.obj) for f in write_facts] == [("wrote_file", "report.txt")]
    assert write_facts[0].confidence == 0.95

    read_outcome = RunOutcome(
        "completed", "done",
        tool_calls_made=[{"name": "fs_read", "args": {"path": "notes.md"}}],
    )
    read_facts = extractor.run("ses_x", "read", read_outcome)
    assert [(f.predicate, f.obj) for f in read_facts] == [("read_file", "notes.md")]


def test_supervisor_stores_facts_after_completion(ctx, aos_home):
    sid = new_session_id()
    ws = Path(aos_home) / "workspaces" / sid
    ws.mkdir(parents=True)
    ctx.db.create_session(sid, "Create a file called report.txt with a summary", str(ws))
    outcome = ctx.supervisor.run(
        sid, "Create a file called report.txt with a summary", str(ws), approved_tools={"fs_write"}
    )
    assert outcome.status == "completed"
    facts = ctx.db.list_facts(limit=10, session_id=sid)
    assert any(f["predicate"] == "wrote_file" and f["object"] == "report.txt" for f in facts)


def test_memory_provider_grounds_followup_work(ctx, aos_home):
    sid = new_session_id()
    ws = Path(aos_home) / "workspaces" / sid
    ws.mkdir(parents=True)
    ctx.db.create_session(sid, "Create a file called notes.md", str(ws))
    ctx.supervisor.run(sid, "Create a file called notes.md", str(ws), approved_tools={"fs_write"})

    from aos.contexts.builtins import MemoryProvider

    state = MemoryProvider(ctx.db).get(sid, str(ws))
    assert "wrote_file" in state
    assert "notes.md" in state


def test_run_evaluators_never_crashes(ctx):
    class Exploding:
        def run(self, session_id, task, outcome):
            raise RuntimeError("bad evaluator")

    class Empty:
        def run(self, session_id, task, outcome):
            return []

    outcome = ctx.supervisor.run(new_session_id(), "hello", "/tmp/x")  # planner/reviewer only
    from aos.agents.runtime import RunOutcome

    result = run_evaluators([Exploding(), Empty()], "s", "t", RunOutcome("completed", "x"))
    assert result == []
