from aos.plugins.base import Plugin, PluginRegistry


def test_plugin_registry_aggregates(ctx):
    plugins = ctx.plugins.all()
    assert len(plugins) == 1
    builtins = plugins[0]
    assert builtins.name == "builtins"
    assert {t.name for t in builtins.tools} == {"fs_list", "fs_read", "fs_write"}
    assert {c.name for c in builtins.context_providers} == {"time", "workspace", "memory"}
    assert {e.name for e in builtins.evaluators} == {"fact-extractor"}


def test_plugin_registry_query_methods(ctx):
    assert {t.name for t in ctx.plugins.tools()} == {"fs_list", "fs_read", "fs_write"}
    assert {p.name for p in ctx.plugins.context_providers()} == {"time", "workspace", "memory"}
    assert ctx.plugins.get("builtins") is not None
    assert ctx.plugins.get("nope") is None


def test_custom_plugin_registers_tools_and_perms(ctx):
    from aos.tools.base import Tool, ToolContext

    class Dummy(Tool):
        name = "dummy_tool"
        description = "test"
        parameters = {"type": "object", "properties": {}}

        def run(self, ctx, **kwargs):
            return "ok"

    plugin = Plugin(name="custom", tools=[Dummy()])
    ctx.plugins.register(plugin)
    ctx.tools.register(Dummy())
    ctx.perms.declare("dummy_tool")

    assert ctx.plugins.get("custom") is not None
    assert ctx.tools.get("dummy_tool") is not None
    assert ctx.perms.check("dummy_tool").decision.value == "ask"
