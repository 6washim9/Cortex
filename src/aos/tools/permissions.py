from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from .base import Tool


class Decision(Enum):
    ALLOW = "allow"
    ASK = "ask"
    DENY = "deny"


@dataclass
class CheckResult:
    decision: Decision
    reason: str


class PermissionEngine:
    """Fail-closed: an unknown tool is always denied. Registered-but-unconfigured
    tools default to 'ask' unless told otherwise."""

    def __init__(self, policies: dict[str, str] | None = None, known: set[str] | None = None) -> None:
        self._policies: dict[str, str] = dict(policies or {})
        self._known: set[str] = set(known or ())
        self._default = "ask"

    def declare(self, name: str) -> None:
        self._known.add(name)

    def set_policy(self, tool: str, policy: str) -> None:
        if policy not in (Decision.ALLOW.value, Decision.ASK.value, Decision.DENY.value):
            raise ValueError(f"invalid policy: {policy}")
        self._policies[tool] = policy

    def set_default(self, policy: str) -> None:
        if policy not in (Decision.ALLOW.value, Decision.ASK.value, Decision.DENY.value):
            raise ValueError(f"invalid policy: {policy}")
        self._default = policy

    def check(self, tool: Tool | str) -> CheckResult:
        name = tool.name if isinstance(tool, Tool) else tool
        if name in self._policies:
            policy = self._policies[name]
        elif name not in self._known:
            return CheckResult(Decision.DENY, "unknown tool")
        else:
            policy = self._default
        if policy == Decision.ALLOW.value:
            return CheckResult(Decision.ALLOW, "allowed by policy")
        if policy == Decision.DENY.value:
            return CheckResult(Decision.DENY, "denied by policy")
        return CheckResult(Decision.ASK, "requires user approval")

    def policy_for(self, name: str) -> str:
        if name in self._policies:
            return self._policies[name]
        if name not in self._known:
            return Decision.DENY.value
        return self._default

    def policies(self) -> dict[str, str]:
        return dict(self._policies)
