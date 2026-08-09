from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..core.config import Config
from ..core.db import DB
from ..core.events import EventBus
from ..core.ids import new_fact_id
from ..providers.base import Provider
from ..providers import ProviderManager
from ..tools.permissions import PermissionEngine
from ..tools.registry import ToolRegistry
from .evaluator import Evaluator, Fact, run_evaluators
from .runtime import AgentRuntime, ApprovalCallback, RunOutcome

PLANNER_SYSTEM = (
    "You are a PLANNER agent. Decompose the user's task into a clear, numbered "
    "plan of concrete steps. Do not execute anything."
)
BUILDER_SYSTEM = (
    "You are a BUILDER agent working in an isolated workspace. Use the available "
    "tools to complete the task the user described. Work only inside the workspace."
)
REVIEWER_SYSTEM = (
    "You are a REVIEWER agent. Produce a short review summary of the work done, "
    "noting what was completed and anything still pending."
)


@dataclass
class SupervisorResult:
    summary: str
    plan: str = ""
    builder: RunOutcome | None = None
    status: str = "completed"  # completed | awaiting_approval | error


class Supervisor:
    """Decomposes a goal into Planner -> Builder -> Reviewer subagent steps.
    The Builder is the only step armed with tools; its every call passes the
    permission engine."""

    def __init__(
        self,
        *,
        providers: ProviderManager,
        tools: ToolRegistry,
        perms: PermissionEngine,
        bus: EventBus,
        config: Config,
        on_approval: ApprovalCallback | None = None,
        db: DB | None = None,
        evaluators: list[Evaluator] | None = None,
        context_providers: list[Any] | None = None,
    ) -> None:
        self.providers = providers
        self.tools = tools
        self.perms = perms
        self.bus = bus
        self.config = config
        self.on_approval = on_approval
        self.db = db
        self.evaluators = evaluators or []
        self.context_providers = context_providers or []

    def _store_facts(self, session_id: str, task: str, outcome: RunOutcome) -> list[Fact]:
        facts = run_evaluators(self.evaluators, session_id, task, outcome)
        for fact in facts:
            if self.db is not None:
                self.db.add_fact(
                    new_fact_id(), session_id, fact.subject, fact.predicate, fact.obj, fact.confidence, fact.source
                )
        if facts and self.bus is not None:
            self.bus.emit(
                "session.facts",
                {"facts": [{"subject": f.subject, "predicate": f.predicate, "object": f.obj} for f in facts]},
                session_id,
            )
        return facts

    def run(
        self,
        session_id: str,
        task: str,
        workspace_dir: str,
        approved_tools: set[str] | None = None,
    ) -> SupervisorResult:
        provider: Provider = self.providers.get(self.config.model)
        common = dict(
            provider=provider,
            tools=self.tools,
            perms=self.perms,
            bus=self.bus,
            session_id=session_id,
            workspace_dir=workspace_dir,
            max_steps=self.config.max_steps,
            on_approval=self.on_approval,
            context_providers=self.context_providers,
        )

        planner = AgentRuntime(**common, system=PLANNER_SYSTEM)
        plan_outcome = planner.run(task)
        self.bus.emit("agent.plan", {"plan": plan_outcome.text}, session_id)
        if plan_outcome.status != "completed":
            return SupervisorResult(plan_outcome.text, plan_outcome.text, None, plan_outcome.status)

        builder = AgentRuntime(**common, system=BUILDER_SYSTEM)
        build_outcome = builder.run(task, approved_tools=approved_tools)
        self.bus.emit("agent.builder", {"status": build_outcome.status, "text": build_outcome.text[:400]}, session_id)
        if build_outcome.status == "awaiting_approval":
            return SupervisorResult(build_outcome.text, plan_outcome.text, build_outcome, "awaiting_approval")
        if build_outcome.status != "completed":
            return SupervisorResult(build_outcome.text, plan_outcome.text, build_outcome, "error")

        self._store_facts(session_id, task, build_outcome)

        reviewer = AgentRuntime(**common, system=REVIEWER_SYSTEM)
        review_outcome = reviewer.run(
            f"Task: {task}\n\nWork completed by the builder agent:\n{build_outcome.text}"
        )
        self.bus.emit("agent.review", {"review": review_outcome.text}, session_id)

        summary = review_outcome.text or build_outcome.text
        self.bus.emit("session.completed", {"summary": summary}, session_id)
        return SupervisorResult(summary, plan_outcome.text, build_outcome, "completed")
