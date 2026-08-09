from __future__ import annotations

from .base import ChatResult, Message, Provider, ToolCall
from .mock import MockProvider


class ProviderManager:
    """Registry of chat providers. Offline by default; swap in real adapters
    (Anthropic/OpenAI/Ollama/...) behind the same interface."""

    def __init__(self) -> None:
        self._providers: dict[str, Provider] = {}
        self.register(MockProvider())

    def register(self, provider: Provider) -> None:
        self._providers[provider.name] = provider

    def get(self, name: str) -> Provider:
        if name not in self._providers:
            raise KeyError(f"unknown provider: {name}")
        return self._providers[name]

    def names(self) -> list[str]:
        return list(self._providers)


__all__ = ["ChatResult", "Message", "Provider", "ToolCall", "MockProvider", "ProviderManager"]
