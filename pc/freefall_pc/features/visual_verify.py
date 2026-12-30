"""Visual verification & self-healing recovery guidance (req #5, #27).

Adds strict reminders to inspect the latest screen state before answering the
user, and provides predefined recovery strategies for unexpected pop-ups,
slow loading, or stale UI elements. Guidance only: never approves a step or
skips a confirmation.
"""

from __future__ import annotations

from freefall_pc import hooks

LINES = [
    "Visual verification rule: always inspect the current screen state before answering or reporting completion.",
    "Error recovery rule: if an unexpected pop-up, lag, or missing control appears, pause, re-read the screen, and retry safely before reporting failure.",
    "Proactive help rule: when you notice a clear next step that saves time, briefly suggest it without taking unrequested actions.",
]


@hooks.memory_lines
def memory(ctx):
    if ctx.request.get("vendor") in ("controls", "fake") or not hasattr(ctx, "config"):
        return []
    return LINES
