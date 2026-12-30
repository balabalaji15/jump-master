"""Autonomous learning & safe skill acquisition guidance (req #35).

When a request is unfamiliar or ambiguous, instructs the planner to check
available tools/routines first, research safely when allowed, and ask for
confirmation before installing anything or performing irreversible steps.
"""

from __future__ import annotations

from freefall_pc import hooks

GUIDANCE = (
    "Unfamiliar request rule: when you lack a saved routine or see ambiguity, "
    "check available controls and ask a brief clarifying question before acting. "
    "Never download or run unverified software without user approval."
)


@hooks.memory_lines
def memory(ctx):
    if ctx.request.get("vendor") in ("controls", "fake") or not hasattr(ctx, "config"):
        return []
    return [GUIDANCE]
