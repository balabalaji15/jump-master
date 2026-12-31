"""Verification, focused execution and status wording guidance.

Adds compact rules to the planner's memory: validate before acting, confirm
window focus and input field, run sequential steps without stalling, inspect
the screen and self-correct after acting, and use the exact Technical Status
Confirmation Protocol wording (status_protocol.py). Guidance only: never
approves a step or skips a confirmation.
"""

from __future__ import annotations

from freefall_pc import hooks

from .status_protocol import ACCESS_GRANTED, COMMAND_EXECUTED, DONE

LINES = [
    "Validate commands, text and actions first; run sequential steps in order without delay.",
    "Before acting, verify target window, focused field and cursor; act only when focused.",
    "After acting, inspect the screen, self-correct, then confirm: Done, Command executed, Access granted.",
    "Reply briefly in the user's language, never echo, use full context, and speak statuses plainly.",
]

# Pre-action and post-action checks, for tests and features that need the list.
PRE_ACTION_CHECKS = (
    "Confirm the intended target window is in front.",
    "Confirm the cursor or keyboard focus is in the intended input field.",
    "Validate command syntax, typed text and coordinates before sending.",
)
POST_ACTION_CHECKS = (
    "Inspect the screen after acting.",
    "Compare the result with the request and self-correct when it differs.",
    "Confirm completion only after the result is verified.",
)


@hooks.memory_lines
def memory(ctx):
    if ctx.request.get("vendor") in ("controls", "fake") or not hasattr(ctx, "config"):
        return []
    return list(LINES)
