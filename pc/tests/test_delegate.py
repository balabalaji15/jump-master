"""Delegation to a coding agent CLI (pc/freefall_pc/features/delegate.py). The desktop
app decides on this PC which words are delegated (features/DelegationRules.cs) and starts a
worker whose only extra field is `delegate`. These tests cover the request's neutral shape,
the HUD's telemetry and states, the agent command lines, retries and stopping."""
import asyncio
import os
import re
import time

import pytest

from freefall_pc import hooks
from freefall_pc.features import delegate


class Ctx:
    def __init__(self, spec):
        self.request = {"delegate": spec} if spec is not None else {}
        self.state = {}
        self.client_seconds = 125
        self.stopping = False
        self.events = []
        self._stop = []

    def emit(self, kind, text="", **data):
        self.events.append({"kind": kind, "text": text, **data})

    def on_stop(self, fn):
        self._stop.append(fn)

    def stop(self):
        if self.stopping:
            return
        self.stopping = True
        for fn in self._stop:
            fn()

    def statuses(self):
        return [e for e in self.events if e["kind"] == "delegation_status"]

    def logs(self):
        return [e for e in self.events if e["kind"] == "delegation_log"]


def neutral_request(tmp_path, **changes):
    fields = dict(vendor="fake", model="demo", key="", task="Build a web app for a bakery",
                  context="", instructions="", desktop=True, mode="dry-run", app="", identity="",
                  approved=True,
                  delegate={"task": "Build a web app for a bakery", "agent": "auto", "cwd": str(tmp_path)})
    fields.update(changes)
    return fields


def test_the_delegation_field_is_declared_and_its_stop_op_is_ready():
    assert hooks.registry().fields.get("delegate") is delegate.check_delegate
    assert hooks.registry().ops.get("delegate_stop") is delegate.stop


def test_a_neutral_request_passes_and_any_extra_field_or_share_is_refused(tmp_path):
    req = neutral_request(tmp_path)
    delegate.check_delegate(req["delegate"], req)
    delegate.check_delegate({"task": "Build an app", "cwd": str(tmp_path)}, req)
    for change in ({"base_url": "https://example.com"}, {"usage_budget": {"requests": 2}},
                   {"live": {"provider": "gemini-live"}}, {"screenshot": "x"}, {"display": {"number": 1}},
                   {"desk": {}}, {"whole": True}, {"exclude_apps": ["keepass"]}, {"time_limit": 60}):
        with pytest.raises(ValueError):
            delegate.check_delegate(req["delegate"], req | change)
    for field, value in (("vendor", "openai"), ("model", "gpt"), ("mode", "background"),
                         ("key", "sk-test"), ("context", "earlier"), ("instructions", "be brief"),
                         ("desktop", False), ("app", "notepad"), ("identity", "1-2"),
                         ("approved", False)):
        with pytest.raises(ValueError):
            delegate.check_delegate(req["delegate"], req | {field: value})


@pytest.mark.parametrize("value", [
    None, {}, {"task": ""}, {"task": "x" * 4001}, {"task": "a\0b"},
    {"task": "Build it", "agent": "unknown"}, {"task": "Build it", "extra": 1},
    {"task": "Build it", "cwd": "relative/path"}, {"task": "Build it", "cwd": "Z:\\no\\such\\folder"},
])
def test_a_bad_delegate_value_is_refused(tmp_path, value):
    req = neutral_request(tmp_path)
    if isinstance(value, dict) and value.get("cwd") == "Z:\\no\\such\\folder" and os.path.isdir("Z:\\no\\such\\folder"):
        pytest.skip("drive Z exists on this machine")
    with pytest.raises(ValueError):
        delegate.check_delegate(value, req)


def test_the_worker_request_validation_accepts_only_the_neutral_shape(tmp_path):
    from freefall_pc import request
    hooks.load_features()
    req = neutral_request(tmp_path)
    assert request.configure(req).provider == "fake:demo"
    with pytest.raises(ValueError):
        request.configure(req | {"base_url": "https://example.com"})
    with pytest.raises(ValueError):
        request.configure(req | {"delegate": {"task": "Build it", "agent": "opencode", "cwd": ""},
                                 "app": "notepad"})


def test_telemetry_has_the_internal_shape_and_a_clock_time():
    now = time.mktime((2027, 1, 1, 9, 8, 7, 0, 0, -1))
    t = delegate.telemetry("OpenCode", "WORKING", "  edited   app.py  ", "Working on the task.", now=now)
    assert set(t) == {"overlay_state", "agent", "status", "step", "progress_hint", "timestamp"}
    assert t == {"overlay_state": "VISIBLE", "agent": "OpenCode", "status": "WORKING",
                 "step": "edited app.py", "progress_hint": "Working on the task.", "timestamp": "09:08:07"}


def test_each_output_line_is_classified_into_the_live_states():
    assert delegate.classify("rg password src")[0] == "SEARCHING"
    assert delegate.classify("find . -name '*.py'")[0] == "SEARCHING"
    assert delegate.classify("pytest tests/test_app.py")[0] == "VERIFYING"
    assert delegate.classify("npm test")[0] == "VERIFYING"
    assert delegate.classify("edit app.py")[0] == "WORKING"
    assert delegate.classify("$ ls")[0] == "WORKING"
    assert delegate.classify("thinking about the layout")[0] == "THINKING"
    state, step, hint = delegate.classify("\x1b[32medit app.py\x1b[0m")
    assert (state, step, hint) == ("WORKING", "edit app.py", "Working on the task.")


def test_the_agent_command_lines_are_noninteractive_and_carry_the_task():
    task, cwd = "Build a bakery site", r"C:\Users\me\Documents"
    opencode = delegate.build_command("opencode", "opencode.exe", task, cwd)
    assert opencode[:2] == ["opencode.exe", "run"] and task in opencode[2] and cwd in opencode[2]
    codex = delegate.build_command("codex", "codex.exe", task, cwd)
    assert codex[:3] == ["codex.exe", "exec", "--skip-git-repo-check"]
    assert codex[codex.index("--sandbox") + 1] == "workspace-write"
    assert codex[codex.index("-C") + 1] == cwd and task in codex[-1]
    aider = delegate.build_command("aider", "aider.exe", task, cwd)
    assert aider[:4] == ["aider.exe", "--yes-always", "--no-auto-commits", "--message"]
    assert task in aider[-1] and cwd in aider[-1]


def test_the_wanted_agent_is_used_first_and_auto_tries_opencode_codex_aider(monkeypatch):
    have = {"codex": "/bin/codex", "aider": "/bin/aider"}
    monkeypatch.setattr(delegate, "find_agent", lambda name, env=None, home=None: have.get(name))
    assert delegate.find_for("aider") == ("/bin/aider", "aider")
    assert delegate.find_for("auto") == ("/bin/codex", "codex")
    monkeypatch.setattr(delegate, "find_agent", lambda name, env=None, home=None: None)
    assert delegate.find_for("opencode") == (None, None)


def test_clean_env_drops_skyfall_settings():
    env = delegate.clean_env({"PATH": "/bin", "FREEFALL_PC_KEY": "secret", "OPENAI_API_KEY": "k"})
    assert env == {"PATH": "/bin", "OPENAI_API_KEY": "k"}


def start_ctx(monkeypatch, spec, run):
    monkeypatch.setattr(delegate, "find_for", lambda want: ("/opt/agents/" + (want if want != "auto" else "opencode"),
                                                           want if want != "auto" else "opencode"))
    monkeypatch.setattr(delegate, "agent_env", lambda exe: {"PATH": "/bin"})
    monkeypatch.setattr(delegate, "run_agent", run)
    ctx = Ctx(spec)
    asyncio.run(delegate.start(ctx))
    return ctx


def test_start_streams_states_logs_and_done_with_telemetry(monkeypatch):
    async def run(argv, cwd, env, on_line, cancel, timeout=delegate.DEADLINE_S):
        assert argv[:2] == ["/opt/agents/opencode", "run"] and env == {"PATH": "/bin"}
        on_line("rg search src")
        on_line("edit app.py")
        on_line("pytest tests")
        on_line("Created the bakery website.")
        return 0, False, False

    ctx = start_ctx(monkeypatch, {"task": "Build a bakery website", "agent": "auto", "cwd": ""}, run)
    statuses = ctx.statuses()
    assert statuses[0]["status"] == "DELEGATING" and statuses[0]["agent"] == "OpenCode"
    assert [s["status"] for s in statuses[1:5]] == ["SEARCHING", "WORKING", "VERIFYING", "THINKING"]
    assert statuses[-1]["status"] == "DONE" and statuses[-1]["summary"] == "Created the bakery website."
    assert statuses[-1]["step"] == "Done."
    for event in statuses:
        for key in ("overlay_state", "agent", "status", "step", "progress_hint", "timestamp"):
            assert key in event, event
        assert event["overlay_state"] == "VISIBLE"
        assert re.fullmatch(r"\d\d:\d\d:\d\d", event["timestamp"]), event
    assert [e["text"] for e in ctx.logs()] == ["rg search src", "edit app.py", "pytest tests",
                                               "Created the bakery website."]
    assert ctx.client_seconds is None and ctx.stopping and "delegate_cancel" not in ctx.state


def test_no_agent_on_this_pc_ends_with_error(monkeypatch):
    monkeypatch.setattr(delegate, "find_for", lambda want: (None, None))
    ctx = Ctx({"task": "Build a web app for a bakery", "agent": "opencode", "cwd": ""})
    asyncio.run(delegate.start(ctx))
    last = ctx.statuses()[-1]
    assert (last["status"], last["agent"], last["code"]) == ("ERROR", "OpenCode", "missing")
    assert last["step"] == "No coding agent found."
    assert "Install OpenCode, Codex or Aider" in last["progress_hint"]
    assert ctx.stopping


def test_an_error_exit_retries_with_retry_counts_and_then_finishes(monkeypatch):
    seen = []

    async def run(argv, cwd, env, on_line, cancel, timeout=delegate.DEADLINE_S):
        seen.append(list(argv))
        if len(seen) < 3:
            on_line("edit app.py")
            return 2, False, False
        on_line("all tests passed")
        return 0, False, False

    ctx = start_ctx(monkeypatch, {"task": "Fix the failing tests", "agent": "opencode", "cwd": ""}, run)
    statuses = ctx.statuses()
    retries = [s for s in statuses if s["status"] == "VERIFYING" and s["step"].startswith("Retry ")]
    assert [(s["step"], s["retry"]) for s in retries] == [("Retry 1/3", 1), ("Retry 2/3", 2)]
    assert len(seen) == 3 and statuses[-1]["status"] == "DONE"
    assert statuses[-1]["summary"] == "all tests passed"


def test_three_failed_attempts_end_with_error(monkeypatch):
    attempts = []

    async def run(argv, cwd, env, on_line, cancel, timeout=delegate.DEADLINE_S):
        attempts.append(1)
        on_line("edit app.py")
        return 3, False, False

    ctx = start_ctx(monkeypatch, {"task": "Fix the failing tests", "agent": "opencode", "cwd": ""}, run)
    assert len(attempts) == 3
    last = ctx.statuses()[-1]
    assert last["status"] == "ERROR" and last["code"] == "exit"
    assert "exit code 3" in last["summary"]
    assert len([s for s in ctx.statuses() if s["status"] == "VERIFYING"]) == 2


def test_delegate_stop_cancels_the_running_agent_and_reports_error(monkeypatch):
    async def scenario():
        ctx = Ctx({"task": "Build a bakery website", "agent": "opencode", "cwd": ""})
        monkeypatch.setattr(delegate, "find_for", lambda want: ("/opt/agents/opencode", "opencode"))
        monkeypatch.setattr(delegate, "agent_env", lambda exe: {"PATH": "/bin"})
        began = asyncio.Event()

        async def run(argv, cwd, env, on_line, cancel, timeout=delegate.DEADLINE_S):
            began.set()
            await cancel.wait()
            return 1, True, False

        monkeypatch.setattr(delegate, "run_agent", run)
        job = asyncio.ensure_future(delegate.start(ctx))
        await asyncio.wait_for(began.wait(), 2)
        await delegate.stop(ctx, {"op": "delegate_stop"})
        await asyncio.wait_for(job, 2)
        return ctx

    ctx = asyncio.run(scenario())
    last = ctx.statuses()[-1]
    assert (last["status"], last["step"], last["code"]) == ("ERROR", "Stopped.", "cancelled")
    assert last["progress_hint"] == "You stopped the delegated task."
    assert ctx.stopping and "delegate_cancel" not in ctx.state
