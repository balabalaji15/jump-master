"""Talking skills: the person's chosen conversation habits reach the model
through request field `skills`, only as untrusted memory text for wording.
pc/freefall_pc/features/skills.py, pc/features/Skills.cs."""

import importlib
from types import SimpleNamespace

import pytest

from freefall_pc import hooks, request, worker


def fresh_feature():
    hooks.load_features()
    from freefall_pc.features import skills

    fresh = hooks.Registry()
    old = hooks.use(fresh)
    importlib.reload(skills)
    return skills, fresh, old


def test_skills_registers_one_field_and_memory_only():
    skills, fresh, old = fresh_feature()
    try:
        assert fresh.config == [] and fresh.client_messages == [] and fresh.brain_messages == []
        assert fresh.ops == {} and fresh.core == []
        assert set(fresh.fields) == {"skills"} and len(fresh.memory) == 1
    finally:
        hooks.use(old)


def test_chosen_skills_reach_the_memory_and_keep_their_order():
    skills, fresh, old = fresh_feature()
    try:
        ctx = SimpleNamespace(request={"vendor": "openai", "skills": ["clarify", "recap", "teach"]},
                              config=SimpleNamespace())
        lines = skills.memory(ctx)
        text = "\n".join(lines)
        assert "ask one short question" in text and "say in one line what was done" in text
        assert "name the next thing" in text
        assert "never approve a step" in text
        assert text.index("ask one short question") < text.index("say in one line what was done")
    finally:
        hooks.use(old)


@pytest.mark.parametrize("value", [None, [], "clarify", ["clarify", "clarify"], ["approve"], ["clarify"] * 9,
                                   [{"name": "clarify"}]])
def test_malformed_skills_are_refused(value):
    hooks.load_features()
    with pytest.raises(ValueError, match="talking skill"):
        hooks.load_features()
        hooks.registry().validate_fields({"vendor": "openai", "skills": value})


def test_a_known_skill_list_passes_validation():
    hooks.load_features()
    hooks.registry().validate_fields({"vendor": "openai", "skills": ["clarify", "outline", "check_back", "recap", "teach"]})


def test_skills_are_not_sent_to_local_commands_or_the_demo():
    skills, fresh, old = fresh_feature()
    try:
        ctx = SimpleNamespace(request={"vendor": "controls", "skills": ["clarify"]}, config=SimpleNamespace())
        assert worker.memory_text(ctx) == ""
        ctx = SimpleNamespace(request={"vendor": "fake", "skills": ["clarify"]}, config=SimpleNamespace())
        assert skills.memory(ctx) == [] and worker.memory_text(ctx) == ""
    finally:
        hooks.use(old)


def test_skills_change_no_guarded_setting():
    skills, fresh, old = fresh_feature()
    try:
        hooks.load_features()
        req = {"vendor": "openai", "model": "gpt-4.1-mini", "key": "sk-test", "task": "hello",
               "context": "", "instructions": "", "desktop": True, "mode": "guide", "app": "",
               "identity": "", "approved": True, "skills": ["clarify", "recap"]}
        hooks.load_features()
        cfg = request.configure(req)
        assert cfg.confirmations is True and cfg.dry_run is True
        memory = worker.memory_text(SimpleNamespace(request=req, config=cfg))
        assert "say in one line what was done" in memory
    finally:
        hooks.use(old)






