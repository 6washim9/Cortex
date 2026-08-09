from __future__ import annotations

from abc import ABC, abstractmethod


class ContextProvider(ABC):
    """Supplies a block of live context that is composed into the agent's
    state before it makes a decision (elizaOS-style Providers)."""

    name: str = ""
    description: str = ""

    @abstractmethod
    def get(self, session_id: str | None, workspace_dir: str) -> str:
        raise NotImplementedError
