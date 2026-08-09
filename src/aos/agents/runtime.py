from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from ..core.events import EventBus
from ..core.ids import new_approval_id
from ..providers.base import Message, Provider
from ..tools.base import ToolContext
from ..tools.permissions import Decision, PermissionEngine
from ..tools.registry import ToolRegistry


@dataclass
class ApprovalRequest:
    id: str
    session_id: str | None
    tool: str
    args: dict[str, Any]


@dataclass
class RunOutcome:
    status: str  # completed | awaiting_approval | error
    text: str = ""
    used_tools: list[str] = field(default_factory=list)
    tool_calls_made: list[dict] = field(default_factory=list)
    approvals: list[ApprovalRequest] = field(default_factory=list)
    steps: int = 0


ApprovalCallback = Callable[[ApprovalRequest], str | None]


class AgentRuntime:
    """A single tool-using agent turn loop. Every tool call passes the
    fail-closed permission engine; anything needing approval halts the loop
    and is recorded."""

    def __init__(
        self,
        *,
        provider: Provider,
        tools: ToolRegistry,
        perms: PermissionEngine,
        bus: EventBus,
        session_id: str | None,
        workspace_dir: str,
        system: str,
        max_steps: int = 8,
        on_approval: ApprovalCallback | None = None,
        context_providers: list[Any] | None = None,
    ) -> None:
        self.provider = provider
        self.tools = tools
        self.perms = perms
        self.bus = bus
        self.session_id = session_id
        self.workspace_dir = workspace_dir
        self.system = system
        self.max_steps = max_steps
        self.on_approval = on_approval
        self.context_providers = context_providers or []

    def _system_prompt(self) -> str:
        if not self.context_providers:
            return self.system
        from ..contexts.composer import compose_state

        state = compose_state(self.context_providers, self.session_id, self.workspace_dir)
        return self.system + ("\n\n" + state if state else "")

    def run(self, task: str, approved_tools: set[str] | None = None) -> RunOutcome:
        approved = set(approved_tools or ())
        messages: list[Message] = [
            Message(role="system", content=self._system_prompt()),
            Message(role="user", content=task),
        ]
        used_tools: list[str] = []
        tool_calls_made: list[dict] = []
        approvals: list[ApprovalRequest] = []

        for step in range(self.max_steps):
            result = self.provider.complete(messages, tools=self.tools.specs())
            self.bus.emit("agent.step", {"step": step, "finish_reason": result.finish_reason}, self.session_id)
            if not result.tool_calls:
                return RunOutcome("completed", result.text, used_tools, tool_calls_made, approvals, step + 1)

            for call in result.tool_calls:
                self.bus.emit("tool.requested", {"name": call.name, "args": call.arguments}, self.session_id)
                check = self.perms.check(call.name)
                if check.decision == Decision.DENY:
                    messages.append(
                        Message("tool", f"Tool '{call.name}' denied: {check.reason}", name=call.name)
                    )
                    continue
                if check.decision == Decision.ASK and call.name not in approved:
                    request = ApprovalRequest(new_approval_id(), self.session_id, call.name, call.arguments)
                    approvals.append(request)
                    record_id = self.on_approval(request) if self.on_approval else None
                    self.bus.emit(
                        "session.approval_required",
                        {"approval_id": request.id, "tool": call.name, "args": call.arguments, "record_id": record_id},
                        self.session_id,
                    )
                    return RunOutcome("awaiting_approval", f"Approval required for tool '{call.name}'", used_tools, tool_calls_made, approvals, step + 1)

                ctx = ToolContext(self.session_id, self.workspace_dir, self.bus)
                output = self.tools.run(call.name, ctx, call.arguments)
                used_tools.append(call.name)
                tool_calls_made.append({"name": call.name, "args": call.arguments})
                messages.append(Message("tool", f"Tool {call.name} args={call.arguments}\nResult:\n{output}", name=call.name))

        return RunOutcome("completed", messages[-1].content, used_tools, tool_calls_made, approvals, self.max_steps)
