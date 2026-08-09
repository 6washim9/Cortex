from __future__ import annotations

from dataclasses import dataclass

from .agents import Supervisor
from .agents.evaluator import FactExtractor
from .agents.runtime import ApprovalRequest
from .contexts.builtins import MemoryProvider, TimeProvider, WorkspaceProvider
from .core.config import DEFAULT_PERMISSIONS, Config, load_config
from .core.db import DB
from .core.events import EventBus
from .plugins.base import Plugin, PluginRegistry
from .providers import ProviderManager
from .tools.builtins import FsList, FsRead, FsWrite
from .tools.permissions import PermissionEngine
from .tools.registry import ToolRegistry


@dataclass
class SystemContext:
    config: Config
    db: DB
    bus: EventBus
    providers: ProviderManager
    tools: ToolRegistry
    perms: PermissionEngine
    supervisor: Supervisor
    plugins: PluginRegistry

    def on_approval(self, request: ApprovalRequest) -> str:
        self.db.add_approval(request.id, request.session_id, request.tool, request.args)
        return request.id


def build_context(config: Config | None = None) -> SystemContext:
    cfg = config or load_config()
    db = DB(cfg.db_path)
    bus = EventBus()
    bus.on_event(lambda ev: db.add_event(ev.id, ev.session_id, ev.type, ev.data))
    providers = ProviderManager()

    plugins = PluginRegistry()
    plugins.register(
        Plugin(
            name="builtins",
            description="Core safe file tools, live context providers, and fact extraction.",
            tools=[FsList(), FsRead(), FsWrite()],
            context_providers=[TimeProvider(), WorkspaceProvider(), MemoryProvider(db)],
            evaluators=[FactExtractor()],
        )
    )

    tools = ToolRegistry()
    for tool in plugins.tools():
        tools.register(tool)
    perms = PermissionEngine(cfg.permissions or DEFAULT_PERMISSIONS)
    for tool in tools.all():
        perms.declare(tool.name)

    ctx = SystemContext(cfg, db, bus, providers, tools, perms, None, plugins)
    ctx.supervisor = Supervisor(
        providers=providers,
        tools=tools,
        perms=perms,
        bus=bus,
        config=cfg,
        on_approval=ctx.on_approval,
        db=db,
        evaluators=plugins.evaluators(),
        context_providers=plugins.context_providers(),
    )
    return ctx
