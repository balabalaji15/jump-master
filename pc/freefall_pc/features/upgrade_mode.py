"""Upgrade command & visual overlay state (req #11, #12, #15).

When the user says "Upgrade", Skyfall enters master-control workflow mode for
the active application, preserves workflow context across transitions, and
emits ``upgrade_overlay`` events so the UI can show an active control pattern
around the target app (always keeping explicit approval gates intact).
"""

from __future__ import annotations

import re

from freefall_pc import hooks

_UPGRADE_RE = re.compile(r"\bupgrade\b", re.IGNORECASE)
_EXIT_RE = re.compile(r"\b(?:exit upgrade|end upgrade|leave upgrade)\b", re.IGNORECASE)


def is_upgrade_command(text: object) -> bool:
    return isinstance(text, str) and bool(_UPGRADE_RE.search(text)) and not _EXIT_RE.search(text)


def is_exit_upgrade(text: object) -> bool:
    return isinstance(text, str) and bool(_EXIT_RE.search(text))


@hooks.on_start
def start(ctx):
    task = str(ctx.request.get("task", ""))
    active = is_upgrade_command(task)
    ctx.state["upgrade_mode"] = {
        "active": active,
        "app": str(ctx.request.get("app", "")),
        "retained_context": task if active else "",
    }
    if active:
        ctx.emit("upgrade_overlay", "Upgrade active.", active=True, app=str(ctx.request.get("app", "")))


@hooks.on_op("upgrade_toggle")
def toggle(ctx, msg):
    state = ctx.state.setdefault("upgrade_mode", {"active": False, "app": "", "retained_context": ""})
    active = bool(msg.get("active", not state["active"]))
    state["active"] = active
    ctx.emit("upgrade_overlay", "Upgrade active." if active else "Upgrade ended.", active=active, app=state.get("app", ""))


@hooks.memory_lines
def memory(ctx):
    if ctx.request.get("vendor") in ("controls", "fake"):
        return []
    state = (getattr(ctx, "state", None) or {}).get("upgrade_mode") or {}
    if not state.get("active"):
        return []
    return [
        "Upgrade mode is active for the target application: coordinate coding and multi-step "
        "workflows thoroughly while retaining active context and obeying all safety approvals."
    ]
