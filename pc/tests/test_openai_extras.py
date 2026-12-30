"""OpenAI reply options: `openai_extras` is accepted only for OpenAI requests,
sets the config fields the provider reads and never changes a guarded setting.
pc/freefall_pc/features/openai_extras.py, pc/features/OpenAiExtras.cs."""

import importlib

import pytest

from freefall_pc import hooks, request


def fresh_feature():
    hooks.load_features()
    from freefall_pc.features import openai_extras

    fresh = hooks.Registry()
    old = hooks.use(fresh)
    importlib.reload(openai_extras)
    return openai_extras, fresh, old


def base(**extra):
    hooks.load_features()
    req = {"vendor": "openai", "model": "gpt-4.1-mini", "key": "sk-test", "task": "hello",
           "context": "", "instructions": "", "desktop": True, "mode": "guide", "app": "",
           "identity": "", "approved": True}
    req.update(extra)
    return req


def test_openai_extras_registers_one_field_and_a_config_hook():
    extras, fresh, old = fresh_feature()
    try:
        assert fresh.client_messages == [] and fresh.brain_messages == [] and fresh.ops == {}
        assert set(fresh.fields) == {"openai_extras"} and len(fresh.config) == 1
    finally:
        hooks.use(old)


def test_reasoning_and_verbosity_reach_the_config():
    extras, fresh, old = fresh_feature()
    try:
        hooks.load_features()
        cfg = request.configure(base(openai_extras={"reasoning": "high", "verbosity": "low"}))
        assert cfg.openai_reasoning_effort == "high" and cfg.openai_verbosity == "low"
        assert cfg.confirmations is True and cfg.dry_run is True
        hooks.load_features()
        cfg = request.configure(base(openai_extras={"reasoning": "medium"}))
        assert cfg.openai_reasoning_effort == "medium" and cfg.openai_verbosity == ""
        hooks.load_features()
        cfg = request.configure(base())
        assert cfg.openai_reasoning_effort == "" and cfg.openai_verbosity == ""
    finally:
        hooks.use(old)


def test_only_openai_may_carry_openai_extras():
    extras, fresh, old = fresh_feature()
    try:
        hooks.load_features()
        with pytest.raises(ValueError, match="OpenAI model"):
            request.configure(base(vendor="anthropic", key="sk-ant", openai_extras={"reasoning": "high"}))
    finally:
        hooks.use(old)


@pytest.mark.parametrize("value", [
    {}, {"reasoning": "max"}, {"verbosity": "brief"}, {"reasoning": "high", "approve": True},
    "high", ["high"], {"reasoning": None},
])
def test_malformed_openai_extras_are_refused(value):
    extras, fresh, old = fresh_feature()
    try:
        hooks.load_features()
        with pytest.raises(ValueError, match="OpenAI"):
            request.configure(base(openai_extras=value))
    finally:
        hooks.use(old)




