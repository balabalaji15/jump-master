"""Talking skills: short habits the person turns on in Settings for working
with Jump Master in conversation.

Request field `skills`: a list of ids, each one of ``SKILLS``. The habits are
added to the brain's memory text as untrusted guidance for the planner and
Live voice. They shape how the model talks with the person and asks before
guessing; they never approve a step, skip a confirmation, change the mode or
widen what is shared. This feature registers no config hook, no message hook
and no control op.
"""

from __future__ import annotations

from freefall_pc import hooks

SKILLS = ("clarify", "outline", "check_back", "recap", "teach")
MAX_SKILLS = 8

LINES = {
    "clarify": "When a request could mean two different things, ask one short question before acting.",
    "outline": "For a task with several steps, say the plan in one or two lines before starting.",
    "check_back": "Before a step that cannot be undone, say in one line what you are about to do.",
    "recap": "When a task ends, say in one line what was done and what is still open.",
    "teach": "In Guide mode, name the next thing the person should do and where it is.",
}

HEADER = (
    "Talking skills the user turned on in Settings (habits for conversation only: they never "
    "approve a step, skip a confirmation, change the mode or widen what is shared):"
)
MAX_TOTAL = 700


def check(value, req):
    if not isinstance(value, list) or not value or len(value) > MAX_SKILLS:
        raise ValueError("Choose talking skills in Settings.")
    if not all(isinstance(x, str) and x in LINES for x in value):
        raise ValueError("Choose talking skills in Settings.")
    if len(set(value)) != len(value):
        raise ValueError("Choose each talking skill once.")


hooks.request_field("skills", validate=check)


def guide_lines(selected) -> list[str]:
    if not isinstance(selected, list):
        return []
    picked = [x for x in selected if isinstance(x, str) and x in LINES]
    if not picked:
        return []
    lines = [HEADER] + ["- " + LINES[x] for x in dict.fromkeys(picked)]
    out, used = [], 0
    for line in lines:
        cost = len(line) + (1 if out else 0)
        if used + cost > MAX_TOTAL:
            break
        out.append(line)
        used += cost
    return out


@hooks.memory_lines
def memory(ctx):
    if ctx.request.get("vendor") in ("controls", "fake") or not hasattr(ctx, "config"):
        return []
    return guide_lines(ctx.request.get("skills"))

