from __future__ import annotations

from dataclasses import dataclass, field

from ..agents.evaluator import Evaluator
from ..contexts.base import ContextProvider
from ..tools.base import Tool


@dataclass
class Plugin:
    """A bundle of capabilities: tools (what it can do), context providers
    (what it knows), and evaluators (what it learns)."""

    name: str
    description: str = ""
    tools: list[Tool] = field(default_factory=list)
    context_providers: list[ContextProvider] = field(default_factory=list)
    evaluators: list[Evaluator] = field(default_factory=list)


class PluginRegistry:
    def __init__(self) -> None:
        self._plugins: list[Plugin] = []

    def register(self, plugin: Plugin) -> None:
        self._plugins.append(plugin)

    def all(self) -> list[Plugin]:
        return list(self._plugins)

    def get(self, name: str) -> Plugin | None:
        return next((p for p in self._plugins if p.name == name), None)

    def tools(self) -> list[Tool]:
        return [t for p in self._plugins for t in p.tools]

    def context_providers(self) -> list[ContextProvider]:
        return [p for pl in self._plugins for p in pl.context_providers]

    def evaluators(self) -> list[Evaluator]:
        return [e for p in self._plugins for e in p.evaluators]
