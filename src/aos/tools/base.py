from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from ..core.events import EventBus


@dataclass
class ToolContext:
    session_id: str | None
    workspace_dir: str
    bus: EventBus | None = None


class Tool(ABC):
    name: str = ""
    description: str = ""
    category: str = "safe"  # safe | risky
    parameters: dict[str, Any] = {}

    def schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

    @abstractmethod
    def run(self, ctx: ToolContext, **kwargs: Any) -> str:
        raise NotImplementedError
