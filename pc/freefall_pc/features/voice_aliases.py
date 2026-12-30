"""Custom voice command aliases (req #22).

Request field ``voice_aliases``: a dict mapping spoken trigger phrases to
expanded instructions (up to 20 entries). Guidance only: expands the person's
own shorthand phrases in memory context without bypassing approvals or modes.
"""

from __future__ import annotations

from freefall.brain.prompt import plain_note
from freefall_pc import hooks

MAX_ALIASES = 20
MAX_KEY = 48
MAX_VALUE = 160
HEADER = (
    "Custom voice commands defined by the user in Settings (shorthand only: "
    "they never approve a step, skip a confirmation or change the mode):"
)


def check(value, req):
    if not isinstance(value, dict) or len(value) > MAX_ALIASES:
        raise ValueError("Keep custom voice commands to 20 entries or fewer.")
    for phrase, action in value.items():
        if not isinstance(phrase, str) or not isinstance(action, str):
            raise ValueError("Each custom voice command needs a trigger and an action.")
        if not phrase.strip() or not action.strip():
            raise ValueError("Custom voice commands cannot be blank.")
        if len(phrase.strip()) > MAX_KEY or len(action.strip()) > MAX_VALUE:
            raise ValueError("Shorten your custom voice command.")


hooks.request_field("voice_aliases", validate=check)


def alias_lines(aliases) -> list[str]:
    if not isinstance(aliases, dict) or not aliases:
        return []
    out = [HEADER]
    for phrase, action in aliases.items():
        k = plain_note(str(phrase))[:MAX_KEY]
        v = plain_note(str(action))[:MAX_VALUE]
        if k and v:
            out.append(f'- When the user says "{k}", do: {v}')
    return out if len(out) > 1 else []


@hooks.memory_lines
def memory(ctx):
    if ctx.request.get("vendor") in ("controls", "fake") or not hasattr(ctx, "config"):
        return []
    return alias_lines(ctx.request.get("voice_aliases"))
