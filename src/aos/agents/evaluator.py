from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .runtime import RunOutcome


@dataclass
class Fact:
    subject: str
    predicate: str
    obj: str
    confidence: float = 0.9
    source: str = ""


class Evaluator:
    """Runs after an agent finishes and extracts structured knowledge
    (elizaOS-style Evaluators). Output is stored and later re-fed as context."""

    name: str = ""
    description: str = ""

    def run(self, session_id: str | None, task: str, outcome: "RunOutcome") -> list[Fact]:
        raise NotImplementedError


class FactExtractor(Evaluator):
    """Deterministic offline fact extraction from the tool calls an agent
    actually made. Deterministic detection: only what really happened."""

    name = "fact-extractor"
    description = "Extracts facts about files read and written during a run."

    def run(self, session_id: str | None, task: str, outcome: "RunOutcome") -> list[Fact]:
        facts: list[Fact] = []
        for call in outcome.tool_calls_made:
            tool = call.get("name")
            args = call.get("args", {})
            path = str(args.get("path", ""))
            if tool == "fs_write" and path:
                facts.append(Fact("agent", "wrote_file", path, 0.95, "fs_write"))
            elif tool == "fs_read" and path:
                facts.append(Fact("agent", "read_file", path, 0.9, "fs_read"))
        return facts


def run_evaluators(
    evaluators: list[Evaluator],
    session_id: str | None,
    task: str,
    outcome: "RunOutcome",
) -> list[Fact]:
    facts: list[Fact] = []
    for evaluator in evaluators:
        try:
            facts.extend(evaluator.run(session_id, task, outcome))
        except Exception:  # noqa: BLE001 - evaluation must never break a run
            continue
    return facts
