from __future__ import annotations

import sys
from pathlib import Path

import typer

from .. import __version__
from ..context import build_context
from ..core.ids import new_session_id
from ..core.log import setup_logging

app = typer.Typer(add_completion=False)


@app.command()
def serve(
    host: str = "127.0.0.1",
    port: int = 8787,
) -> None:
    """Start the daemon (REST + WebSocket)."""
    ctx = build_context()
    import uvicorn

    from .app import create_app

    uvicorn.run(
        create_app(ctx),
        host=host,
        port=port,
        log_level=ctx.config.log_level.lower(),
    )


@app.command()
def run(
    task: str,
    approve: bool = typer.Option(False, "--approve", help="Pre-approve risky tool calls (e.g. fs_write)"),
) -> None:
    """Run a task through the supervisor (offline demo)."""
    ctx = build_context()
    session_id = new_session_id()
    workspace = str(Path(ctx.config.workspace_root) / session_id)
    Path(workspace).mkdir(parents=True, exist_ok=True)
    ctx.db.create_session(session_id, task, workspace)
    approved = {"fs_write"} if approve else set()
    outcome = ctx.supervisor.run(session_id, task, workspace, approved)
    ctx.db.set_session_status(session_id, outcome.status)
    typer.echo("Plan:\n" + outcome.plan)
    typer.echo("\nSummary:")
    typer.echo(outcome.summary)
    if outcome.status != "completed":
        raise typer.Exit(code=1)


@app.command()
def version() -> None:
    """Print the version."""
    typer.echo(__version__)


@app.command()
def demo() -> None:
    """Run a fixed end-to-end demo task offline."""
    run("Create a file called report.txt that contains a summary of the project", approve=True)


@app.command()
def doctor() -> None:
    """Diagnose the install."""
    ok = True
    try:
        ctx = build_context()
        typer.echo(f"[ok] config home: {ctx.config.home_dir}")
        typer.echo(f"[ok] database: {ctx.config.db_path}")
        typer.echo(f"[ok] providers: {', '.join(ctx.providers.names())}")
        typer.echo(f"[ok] tools: {', '.join(t.name for t in ctx.tools.all())}")
        perms = ctx.perms.policies()
        typer.echo(f"[ok] permissions: {perms}")
    except Exception as exc:  # noqa: BLE001 - doctor reports failures honestly
        typer.echo(f"[fail] {exc}", err=True)
        ok = False
    if not ok:
        raise typer.Exit(code=1)


def main() -> None:
    setup_logging()
    app()


if __name__ == "__main__":
    main()
