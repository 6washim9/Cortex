from __future__ import annotations

from ..core.events import EventBus
from .base import Tool, ToolContext


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def all(self) -> list[Tool]:
        return list(self._tools.values())

    def specs(self) -> list[dict]:
        return [t.schema() for t in self._tools.values()]

    def run(self, name: str, ctx: ToolContext, args: dict) -> str:
        tool = self.get(name)
        if tool is None:
            return f"ERROR: unknown tool '{name}'"
        try:
            result = tool.run(ctx, **args)
        except Exception as exc:  # tool errors are surfaced, never fatal
            return f"ERROR: tool '{name}' failed: {exc}"
        if ctx.bus is not None:
            ctx.bus.emit(
                "tool.result",
                {"name": name, "args": args, "truncated_result": result[:300]},
                ctx.session_id,
            )
        return result
