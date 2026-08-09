from __future__ import annotations

import asyncio
import contextlib
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from .. import __version__
from ..agents.runtime import RunOutcome
from ..context import SystemContext
from ..core.events import Event
from ..core.ids import new_message_id, new_session_id
from ..providers.base import Message
from .escalate import should_escalate


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)


class SessionRequest(BaseModel):
    task: str = Field(min_length=1)
    approved_tools: list[str] = Field(default_factory=list)


class ApprovalAction(BaseModel):
    action: str = Field(pattern="^(approve|deny)$")


def _workspace_for(ctx: SystemContext, session_id: str) -> str:
    root = Path(ctx.config.workspace_root)
    ws = root / session_id
    ws.mkdir(parents=True, exist_ok=True)
    return str(ws)


def _quick_answer(ctx: SystemContext, message: str) -> str:
    provider = ctx.providers.get(ctx.config.model)
    return provider.complete([Message(role="user", content=message)]).text


def create_app(ctx: SystemContext) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI):
        ctx.bus.bind_loop(asyncio.get_running_loop())
        yield
        ctx.db.close()

    app = FastAPI(title="Agent OS daemon", version=__version__, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=ctx.config.cors_origins,
        allow_origin_regex=r"https?://.*\.monkeycode-ai\.live",
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.state.ctx = ctx

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    async def index() -> str:
        return """
        <!doctype html>
        <html lang="en">
        <head>
          <meta charset="utf-8">
          <meta name="viewport" content="width=device-width, initial-scale=1">
          <title>Agent OS daemon</title>
          <style>
            body { font-family: -apple-system, 'Segoe UI', Roboto, sans-serif;
                   background: #0b0e14; color: #d6dce8; margin: 0; padding: 48px 24px;
                   display: flex; justify-content: center; }
            .card { max-width: 640px; }
            h1 { font-size: 24px; margin: 0 0 8px; }
            p { color: #8b94a7; line-height: 1.6; }
            code { background: #1a2133; padding: 2px 6px; border-radius: 6px; font-size: 13px; }
            a { color: #4f8cff; }
            ul { padding-left: 20px; }
          </style>
        </head>
        <body>
          <div class="card">
            <h1>Agent OS daemon</h1>
            <p>This is the API daemon (port 8787). The visual control center is the
               dashboard served on port 3000.</p>
            <p>Try: <code>GET /api/health</code> · <code>GET /api/plugins</code> ·
               <code>POST /api/chat</code> · <code>WS /ws/sessions/{id}</code> ·
               interactive docs at <code><a href="/docs">/docs</a></code></p>
          </div>
        </body>
        </html>
        """

    async def _runner(session_id: str, task: str, workspace: str, approved_tools: set[str]) -> None:
        ctx.bus.emit("session.started", {"task": task}, session_id)
        try:
            outcome = await asyncio.to_thread(
                ctx.supervisor.run, session_id, task, workspace, approved_tools
            )
            status = "completed" if outcome.status == "completed" else ("awaiting_approval" if outcome.status == "awaiting_approval" else "failed")
            ctx.db.set_session_status(session_id, status)
            if outcome.status != "completed":
                ctx.bus.emit("session.failed", {"reason": outcome.summary}, session_id)
            else:
                ctx.db.add_message(new_message_id(), session_id, "assistant", outcome.summary)
                ctx.bus.emit("session.message", {"role": "assistant", "content": outcome.summary}, session_id)
        except Exception as exc:
            ctx.db.set_session_status(session_id, "failed")
            ctx.bus.emit("session.error", {"error": str(exc)}, session_id)
            raise

    def _start_session(task: str, approved_tools: list[str] | None = None) -> tuple[str, str]:
        session_id = new_session_id()
        workspace = _workspace_for(ctx, session_id)
        ctx.db.create_session(session_id, task, workspace)
        approved = set(approved_tools or ())
        asyncio.create_task(_runner(session_id, task, workspace, approved))
        return session_id, workspace

    @app.get("/api/health")
    async def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "version": __version__,
            "model": ctx.config.model,
            "providers": ctx.providers.names(),
            "offline": True,
        }

    @app.get("/api/tools")
    async def tools_list() -> dict[str, Any]:
        return {
            "tools": ctx.tools.specs(),
            "permissions": {t.name: ctx.perms.policy_for(t.name) for t in ctx.tools.all()},
        }

    @app.get("/api/plugins")
    async def plugins_list() -> dict[str, Any]:
        return {
            "plugins": [
                {
                    "name": p.name,
                    "description": p.description,
                    "tools": [t.name for t in p.tools],
                    "context_providers": [c.name for c in p.context_providers],
                    "evaluators": [e.name for e in p.evaluators],
                }
                for p in ctx.plugins.all()
            ]
        }

    @app.get("/api/facts")
    async def facts_list(limit: int = 20) -> dict[str, Any]:
        return {"facts": ctx.db.list_facts(limit=limit)}

    @app.post("/api/chat")
    async def chat(req: ChatRequest) -> dict[str, Any]:
        if should_escalate(req.message):
            session_id, _ = _start_session(req.message)
            return {
                "escalated": True,
                "session_id": session_id,
                "reason": "message looks like sustained work",
            }
        return {"escalated": False, "answer": _quick_answer(ctx, req.message)}

    @app.post("/api/sessions")
    async def create_session(req: SessionRequest) -> dict[str, Any]:
        session_id, _ = _start_session(req.task, req.approved_tools)
        return {"session_id": session_id, "status": "running"}

    @app.get("/api/sessions")
    async def sessions() -> dict[str, Any]:
        return {"sessions": ctx.db.list_sessions()}

    @app.get("/api/sessions/{session_id}")
    async def session_detail(session_id: str) -> dict[str, Any]:
        session = ctx.db.get_session(session_id)
        if session is None:
            raise HTTPException(status_code=404, detail="session not found")
        return {
            "session": session,
            "messages": ctx.db.list_messages(session_id),
            "approvals": ctx.db.list_pending_approvals(session_id),
            "facts": ctx.db.list_facts(limit=10, session_id=session_id),
        }

    @app.get("/api/sessions/{session_id}/events")
    async def session_events(session_id: str) -> dict[str, Any]:
        session = ctx.db.get_session(session_id)
        if session is None:
            raise HTTPException(status_code=404, detail="session not found")
        return {"events": ctx.db.list_events(session_id)}

    @app.post("/api/approvals/{approval_id}")
    async def resolve_approval(approval_id: str, body: ApprovalAction) -> dict[str, Any]:
        record = ctx.db.get_approval(approval_id)
        if record is None:
            raise HTTPException(status_code=404, detail="approval not found")
        if record["status"] != "pending":
            raise HTTPException(status_code=409, detail="approval already resolved")
        session = ctx.db.get_session(record["session_id"])
        if session is None:
            raise HTTPException(status_code=404, detail="session not found")
        ctx.db.resolve_approval(approval_id, body.action)
        ctx.bus.emit("session.approval", {"approval_id": approval_id, "action": body.action}, record["session_id"])
        if body.action == "approve":
            approved = {record["tool"]}
            asyncio.create_task(
                _runner(session["id"], session["task"], session["workspace"], approved)
            )
        return {"approval_id": approval_id, "action": body.action, "status": "resolved"}

    @app.websocket("/ws/sessions/{session_id}")
    async def ws_session(websocket: WebSocket, session_id: str) -> None:
        await websocket.accept()
        session = ctx.db.get_session(session_id)
        if session is not None:
            await websocket.send_text(
                Event(
                    "session.replay",
                    {
                        "status": session["status"],
                        "events": ctx.db.list_events(session_id),
                        "messages": ctx.db.list_messages(session_id),
                        "approvals": ctx.db.list_pending_approvals(session_id),
                        "facts": ctx.db.list_facts(limit=10, session_id=session_id),
                    },
                    session_id,
                ).to_json()
            )
        try:
            async for event in ctx.bus.subscribe(session_id):
                await websocket.send_text(event.to_json())
        except WebSocketDisconnect:
            return

    return app
