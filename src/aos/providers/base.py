from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Message:
    role: str  # system | user | assistant | tool
    content: str
    name: str | None = None


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any] = field(default_factory=dict)


@dataclass
class ChatResult:
    text: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    finish_reason: str = "stop"


class Provider(ABC):
    name: str = "base"

    @abstractmethod
    def complete(self, messages: list[Message], tools: list[dict] | None = None) -> ChatResult:
        raise NotImplementedError

    def model_name(self) -> str:
        return self.name
