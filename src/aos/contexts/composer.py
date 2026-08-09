from __future__ import annotations

from .base import ContextProvider


def compose_state(
    providers: list[ContextProvider],
    session_id: str | None,
    workspace_dir: str,
) -> str:
    """Compose provider outputs into one state block injected into the agent's
    system prompt before each run. Providers are honest: a failure surfaces as
    an explicit message rather than a fabricated value."""
    blocks: list[str] = []
    for provider in providers:
        try:
            text = provider.get(session_id, workspace_dir)
        except Exception as exc:  # noqa: BLE001 - context must never crash a run
            text = f"(provider '{provider.name}' unavailable: {exc})"
        if text:
            blocks.append(f"[{provider.name}] {text}")
    if not blocks:
        return ""
    return "--- context ---\n" + "\n\n".join(blocks) + "\n--- end context ---"
