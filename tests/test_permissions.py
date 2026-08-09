import pytest

from aos.tools.permissions import Decision, PermissionEngine
from aos.tools.registry import ToolRegistry
from aos.tools.builtins import register_builtins


def test_fail_closed_unknown_tool_denied():
    perms = PermissionEngine()
    result = perms.check("nonexistent_tool")
    assert result.decision is Decision.DENY


def test_configured_policies():
    perms = PermissionEngine({"fs_read": "allow", "fs_write": "ask", "shell": "deny"})
    assert perms.check("fs_read").decision is Decision.ALLOW
    assert perms.check("fs_write").decision is Decision.ASK
    assert perms.check("shell").decision is Decision.DENY


def test_invalid_policy_rejected():
    perms = PermissionEngine()
    with pytest.raises(ValueError):
        perms.set_policy("fs_read", "maybe")


def test_policy_can_be_changed_at_runtime():
    perms = PermissionEngine({"fs_write": "ask"})
    assert perms.check("fs_write").decision is Decision.ASK
    perms.set_policy("fs_write", "deny")
    assert perms.check("fs_write").decision is Decision.DENY


def test_default_is_ask_for_registered_tools():
    registry = ToolRegistry()
    register_builtins(registry)
    perms = PermissionEngine(known={t.name for t in registry.all()})
    for tool in registry.all():
        assert perms.check(tool).decision is Decision.ASK
