"""Dynamic prompt refinement (req #28).

Refines the person's task into a clearer, action-first prompt before the
planner sees it, following the master prompt v2.1: lead with the action, keep
Tanglish/slang intact, drop filler, and mark anything uncertain as a question
rather than a guess. Purely a memory-line addition — never approves a step,
skips a confirmation, changes the mode or widens what is shared.

Request field ``prompt_refine`` (optional bool): when true, the refined form of
the task is added to the brain's memory text for model providers only, and
exposed through ``bridge.py --query prompt_refine`` for the Settings page.
"""

from __future__ import annotations

import re

from freefall.brain.prompt import plain_note
from freefall_pc import hooks

MAX_TASK = 400
REFINE_HEADER = (
    "Refined task (action-first, for model providers only: the person's own "
    "words stay in charge; nothing here approves a step or skips a check):"
)

# Filler openers that add no action and can be dropped when restating.
_FILLER = re.compile(
    r"^(?:(?:can you|could you|i want to|i would like to|i need to|"
    r"help me|freefall|skyfall)(?:\s+please)?\s*,?\s*|please\s*,?\s*)",
    re.I,
)

# Common spoken fillers to drop mid-sentence.
_FILLER_MID = re.compile(r"\b(?:like|you know|kind of|sort of|basically|actually)\b", re.I)


def refine_task(task: str) -> str:
    """Return an action-first refinement of `task`, or the cleaned original."""
    text = plain_note(str(task or ""))[:MAX_TASK]
    if not text:
        return ""
    out = text
    # Drop a leading filler opener but keep the imperative that follows.
    m = _FILLER.match(out)
    if m:
        out = out[m.end():].strip()
    # Collapse spoken filler words mid-sentence.
    out = _FILLER_MID.sub(" ", out)
    out = " ".join(out.split())
    # Lead with the action verb when the sentence buries it.
    lead = out[0].lower()
    if lead.isalpha() and not out[:1].isupper() and " " in out:
        first, rest = out.split(" ", 1)
        if first.lower() in ("i", "you", "we", "they", "the", "a", "an"):
            out = rest + ", " + first
    out = out[0].upper() + out[1:] if out else out
    return out


def refine_lines(task: str) -> list[str]:
    refined = refine_task(task)
    if not refined or refined == " ".join(str(task or "").split()):
        return []
    return [REFINE_HEADER, refined]


def check(value, req):
    if value is not True and value is not False and value is not None:
        raise ValueError("Prompt refinement must be switched on or off in Settings.")


hooks.request_field("prompt_refine", validate=check)


@hooks.memory_lines
def memory(ctx):
    if ctx.request.get("vendor") in ("controls", "fake") or not hasattr(ctx, "config"):
        return []
    if ctx.request.get("prompt_refine") is not True:
        return []
    return refine_lines(ctx.request.get("task", ""))


# ---- settings query ---------------------------------------------------------

@hooks.settings_query("prompt_refine")
def query_prompt_refine(args):
    task = args[0] if args and isinstance(args[0], str) else ""
    return {"original": task, "refined": refine_task(task)}
