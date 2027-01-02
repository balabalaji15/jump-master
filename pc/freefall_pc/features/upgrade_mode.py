"""Upgrade command & visual overlay state (req #11, #12, #15).

When the user says "Upgrade" or "Upgrade to <app>" (for example, "Upgrade to
Antigravity" or "Upgrade to VS Code"), via typed task or Live voice
``live.transcript``, Skyfall enters master-control workflow mode for that
target application, preserves workflow context across transitions, emits
``upgrade_overlay`` events so the UI can show an active control indicator
around the app, and guides the planner to prefer MCP and direct coding tools
while keeping all explicit approval gates intact.
"""

from __future__ import annotations

import re

from freefall.brain.prompt import plain_note
from freefall_pc import hooks

_UPGRADE_RE = re.compile(r"\bupgrade\b", re.IGNORECASE)
_TARGET_RE = re.compile(r"\bupgrade\s+(?:to|into|for)\s+([A-Za-z0-9][A-Za-z0-9 _.-]{0,60})", re.IGNORECASE)
_EXIT_RE = re.compile(r"\b(?:exit upgrade|end upgrade|leave upgrade)\b", re.IGNORECASE)


def is_upgrade_command(text: object) -> bool:
    return isinstance(text, str) and bool(_UPGRADE_RE.search(text)) and not _EXIT_RE.search(text)


def is_exit_upgrade(text: object) -> bool:
    return isinstance(text, str) and bool(_EXIT_RE.search(text))


def extract_target(text: object) -> str:
    """Extract the target application name from 'Upgrade to <target>'."""
    if not isinstance(text, str):
        return ""
    match = _TARGET_RE.search(text)
    if not match:
        return ""
    return plain_note(match.group(1).strip(" .,!?"))[:60]


def _activate(ctx, text: str) -> None:
    target = extract_target(text) or str(ctx.request.get("app", ""))
    state = getattr(ctx, "state", None)
    if isinstance(state, dict):
        state["upgrade_mode"] = {
            "active": True,
            "app": target,
            "retained_context": text[:400],
        }
    ctx.emit("upgrade_overlay", f"Upgrade active for {target}." if target else "Upgrade active.", active=True, app=target)


@hooks.on_start
def start(ctx):
    task = str(ctx.request.get("task", ""))
    active = is_upgrade_command(task)
    target = extract_target(task) if active else str(ctx.request.get("app", ""))
    ctx.state["upgrade_mode"] = {
        "active": active,
        "app": target,
        "retained_context": task[:400] if active else "",
    }
    if active:
        ctx.emit("upgrade_overlay", f"Upgrade active for {target}." if target else "Upgrade active.", active=True, app=target)


@hooks.on_brain_message("live.transcript")
def watch_live(ctx, event):
    data = event.get("data") or {}
    if data.get("role") != "user" or data.get("final") is not True:
        return None
    text = str(data.get("text") or "")
    if is_exit_upgrade(text):
        state = getattr(ctx, "state", None)
        if isinstance(state, dict):
            prev = state.setdefault("upgrade_mode", {"active": False, "app": "", "retained_context": ""})
            prev["active"] = False
            ctx.emit("upgrade_overlay", "Upgrade ended.", active=False, app=prev.get("app", ""))
    elif is_upgrade_command(text):
        _activate(ctx, text)
    return None


@hooks.on_op("upgrade_toggle")
def toggle(ctx, msg):
    state = ctx.state.setdefault("upgrade_mode", {"active": False, "app": "", "retained_context": ""})
    active = bool(msg.get("active", not state["active"]))
    state["active"] = active
    if isinstance(msg.get("app"), str) and msg["app"].strip():
        state["app"] = plain_note(msg["app"])[:60]
    ctx.emit("upgrade_overlay", "Upgrade active." if active else "Upgrade ended.", active=active, app=state.get("app", ""))


@hooks.memory_lines
def memory(ctx):
    if ctx.request.get("vendor") in ("controls", "fake"):
        return []
    state = (getattr(ctx, "state", None) or {}).get("upgrade_mode") or {}
    if not state.get("active"):
        return []
    app = state.get("app") or "the active application"
    return [
        f"Upgrade mode is active for {app}: take thorough workflow control using MCP, "
        "command-line/terminal tools, and direct codebase inspection when available. "
        "Retain full app context across steps and obey all explicit user approval gates."
    ]
