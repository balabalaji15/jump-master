"""New master-prompt v2.1 runtime features under pc/freefall_pc/features.

- voice_aliases: plain and structured JSON/graph macros
- habits: learned next-command prediction
- prompt_refine: dynamic action-first task refinement
- plugins: modular plugin introspection
- resource_guard: CPU/latency telemetry, smart cache, critical voice alerts
"""

import importlib
from types import SimpleNamespace

import pytest

from freefall_pc import hooks, request, worker
from freefall_pc.context import TaskContext


def fresh_feature(module_name):
    hooks.load_features()
    mod = importlib.import_module("freefall_pc.features." + module_name)
    fresh = hooks.Registry()
    old = hooks.use(fresh)
    importlib.reload(mod)
    return mod, fresh, old


# ---- voice aliases ----------------------------------------------------------

def test_voice_aliases_registers_structured_macro_field():
    mod, fresh, old = fresh_feature("voice_aliases")
    try:
        assert set(fresh.fields) == {"voice_aliases"}
        assert fresh.core == [] and fresh.ops == {}
    finally:
        hooks.use(old)


def test_voice_alias_validation_accepts_plain_and_macro():
    mod, fresh, old = fresh_feature("voice_aliases")
    try:
        mod.check({"clean desk": "sort my downloads folder"}, {})
        mod.check({"deploy": {"steps": ["build", "push"], "conditions": ["green build"]}}, {})
        mod.check({"next": {"action": "open inbox", "next": "read mail"}}, {})
    finally:
        hooks.use(old)


def test_voice_alias_validation_refuses_bad_macro():
    mod, fresh, old = fresh_feature("voice_aliases")
    try:
        with pytest.raises(ValueError):
            mod.check({"x": {"steps": []}}, {})  # empty steps
        with pytest.raises(ValueError):
            mod.check({"x": {"bogus": 1}}, {})  # unknown field
        with pytest.raises(ValueError):
            mod.check({"x": {"action": ""}}, {})  # empty action
    finally:
        hooks.use(old)


def test_voice_alias_expand_follows_next_links_with_cycle_protection():
    mod, fresh, old = fresh_feature("voice_aliases")
    try:
        aliases = {
            "start": {"action": "open app", "next": "continue"},
            "continue": {"steps": ["click go", "wait"]},
        }
        out = mod.expand_macro(aliases, "start")
        assert out["trigger"] == "start"
        assert out["steps"] == ["open app", "click go", "wait"]
        # cycle: start -> continue -> start should stop
        aliases2 = {"a": {"action": "one", "next": "b"}, "b": {"action": "two", "next": "a"}}
        out2 = mod.expand_macro(aliases2, "a")
        assert out2["steps"] == ["one", "two"]
        assert mod.expand_macro(aliases, "no such phrase") is None
    finally:
        hooks.use(old)


# ---- habits -----------------------------------------------------------------

def test_habits_learns_and_predicts_next_command():
    mod, fresh, old = fresh_feature("habits")
    try:
        ctx = SimpleNamespace(request={"vendor": "openai", "habits": True}, config=SimpleNamespace())
        mod.record(ctx, "live_text", "open inbox")
        mod.record(ctx, "live_text", "read mail")
        mod.record(ctx, "live_text", "open inbox")
        # last phrase is "open inbox"; what follows it is "read mail"
        assert mod.predictions_for("live_text") == ["read mail"]
        assert mod.predictions_for("other") == []
    finally:
        hooks.use(old)


def test_habits_memory_lines_are_guidance_only():
    mod, fresh, old = fresh_feature("habits")
    try:
        ctx = SimpleNamespace(request={"vendor": "openai", "habits": True}, config=SimpleNamespace())
        mod.record(ctx, "answer", "deploy site")
        mod.record(ctx, "answer", "check status")
        mod.record(ctx, "answer", "deploy site")
        lines = mod.memory(ctx)
        text = "\n".join(lines)
        assert any("guidance only" in line for line in lines)
        assert "check status" in text
    finally:
        hooks.use(old)


def test_habits_off_by_default_and_refuses_bad_values():
    mod, fresh, old = fresh_feature("habits")
    try:
        with pytest.raises(ValueError):
            mod.check("yes", {})
        ctx = SimpleNamespace(request={"vendor": "openai"}, config=SimpleNamespace())
        assert mod.memory(ctx) == []
    finally:
        hooks.use(old)


# ---- prompt refine ----------------------------------------------------------

def test_prompt_refine_makes_action_first():
    mod, fresh, old = fresh_feature("prompt_refine")
    try:
        assert mod.refine_task("can you please open the inbox now") == "Open the inbox now"
        assert mod.refine_task("i want to deploy the site") == "Deploy the site"
        assert mod.refine_task("open the inbox") == "Open the inbox"
        assert mod.refine_task("") == ""
    finally:
        hooks.use(old)


def test_prompt_refine_memory_lines_and_query():
    mod, fresh, old = fresh_feature("prompt_refine")
    try:
        ctx = SimpleNamespace(
            request={"vendor": "openai", "prompt_refine": True,
                     "task": "can you open the inbox"},
            config=SimpleNamespace())
        lines = mod.memory(ctx)
        assert "Refined task" in "\n".join(lines)
        assert "Open the inbox" in "\n".join(lines)
        q = mod.query_prompt_refine(["can you open the inbox"])
        assert q["refined"] == "Open the inbox"
        assert q["original"] == "can you open the inbox"
    finally:
        hooks.use(old)


# ---- plugins ----------------------------------------------------------------

def test_plugins_list_loaded_features():
    mod, fresh, old = fresh_feature("plugins")
    try:
        plugins = mod.loaded_plugins()
        names = {p["name"] for p in plugins}
        assert "voice_aliases" in names and "habits" in names and "plugins" in names
        for p in plugins:
            assert isinstance(p["fields"], list)
    finally:
        hooks.use(old)


# ---- resource guard ---------------------------------------------------------

def test_resource_guard_cpu_latency_and_smart_cache():
    mod, fresh, old = fresh_feature("resource_guard")
    try:
        # latency recording + summary
        mod.record_latency("tool.x", 100.0)
        mod.record_latency("tool.x", 900.0)
        s = mod.latency_summary(window_seconds=600)
        assert s["count"] == 2 and s["max_ms"] == 900.0
        # smart cache bounded TTL
        c = mod.smart_cache()
        c.set("k", "v")
        assert c.get("k") == "v"
        c.clear()
        assert c.get("k") is None
        # critical voice alert
        crit = {"level": "critical", "anomalies": [
            {"metric": "memory", "level": "critical",
             "message": "Memory use is very high (95%)."}]}
        assert mod.critical_voice_alert(crit) == "Alert: memory critically high."
        assert mod.critical_voice_alert({"level": "ok"}) == ""
    finally:
        hooks.use(old)


# ---- new fields do not weaken guarded settings ------------------------------

def test_new_feature_fields_keep_guarded_settings():
    hooks.load_features()
    try:
        req = {"vendor": "openai", "model": "gpt-4.1-mini", "key": "sk-test", "task": "hello",
               "context": "", "instructions": "", "desktop": True, "mode": "guide", "app": "",
               "identity": "", "approved": True, "habits": True, "prompt_refine": True,
               "plugins": ["voice_aliases"]}
        cfg = request.configure(req)
        assert cfg.confirmations is True and cfg.dry_run is True
    finally:
        # leave the shared registry loaded as the tests found it
        pass
