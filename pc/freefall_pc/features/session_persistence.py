"""Task completion persistence & cross-app session state (req #3, #9, #29).

Maintains the active task session context in local memory (``data_dir/memory/``)
until the user explicitly closes it or starts a fresh unrelated workflow.
Exposes ``close_session`` control op so the UI or voice can end the session on
command. Never approves a step or widens sharing.
"""

from __future__ import annotations

from freefall_pc import hooks

CLOSE_PHRASES = ("close session", "end session", "close this task", "we are done", "done with this session")


def is_close_command(text: object) -> bool:
    if not isinstance(text, str):
        return False
    low = " ".join(text.lower().split())
    return any(p in low for p in CLOSE_PHRASES)


@hooks.on_start
def init_session(ctx):
    ctx.state["session_persistence"] = {
        "active": True,
        "app": str(ctx.request.get("app", "")),
        "task": str(ctx.request.get("task", "")),
    }


@hooks.on_op("close_session")
def close_op(ctx, msg):
    state = ctx.state.get("session_persistence")
    if isinstance(state, dict):
        state["active"] = False
    ctx.emit("session_closed", "Task session closed.")
    ctx.stop()


@hooks.memory_lines
def memory(ctx):
    if ctx.request.get("vendor") in ("controls", "fake") or not hasattr(ctx, "config"):
        return []
    return [
        "Keep the active task context across app switches until the user explicitly asks to close the session. "
        "Verify UI transitions when switching between applications."
    ]
