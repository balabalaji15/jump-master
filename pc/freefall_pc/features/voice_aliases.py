"""Custom voice command aliases and structured JSON/graph macros (req #22).

Request field ``voice_aliases``: a dict mapping spoken trigger phrases to either:
- a plain instruction string (``"clean desk": "sort my downloads folder"``), or
- a structured macro dict (``{"steps": ["...", "..."], "conditions": [...]}``
  or ``{"action": "...", "next": "..."}``) representing a multi-step workflow.

Up to 20 entries. Guidance only: expands the person's own shorthand phrases in
memory context without bypassing approvals, confirmations or modes.
"""

from __future__ import annotations

from freefall.brain.prompt import plain_note
from freefall_pc import hooks

MAX_ALIASES = 20
MAX_KEY = 48
MAX_VALUE = 160
MAX_STEPS = 8
MAX_CONDITIONS = 4
HEADER = (
    "Custom voice commands defined by the user in Settings (shorthand only: "
    "they never approve a step, skip a confirmation or change the mode):"
)


def _check_macro(value: dict) -> None:
    allowed = {"action", "steps", "conditions", "next", "tags", "description"}
    if set(value) - allowed:
        raise ValueError("Custom voice macro contains an unknown field.")
    has_action = False
    if "action" in value:
        act = value["action"]
        if not isinstance(act, str) or not act.strip() or len(act.strip()) > MAX_VALUE:
            raise ValueError("Macro action must be a non-empty string under 160 characters.")
        has_action = True
    if "steps" in value:
        steps = value["steps"]
        if not isinstance(steps, list) or not steps or len(steps) > MAX_STEPS:
            raise ValueError("Macro steps must be a list of 1 to 8 instructions.")
        for step in steps:
            if not isinstance(step, str) or not step.strip() or len(step.strip()) > MAX_VALUE:
                raise ValueError("Each macro step must be a non-empty string under 160 characters.")
        has_action = True
    if not has_action:
        raise ValueError("Custom voice macro needs an action or steps.")
    if "conditions" in value:
        conds = value["conditions"]
        if not isinstance(conds, list) or len(conds) > MAX_CONDITIONS:
            raise ValueError("Macro conditions must be a list of up to 4 items.")
        for c in conds:
            if not isinstance(c, str) or not c.strip() or len(c.strip()) > MAX_VALUE:
                raise ValueError("Each macro condition must be a short string.")
    for opt in ("next", "description"):
        if opt in value:
            v = value[opt]
            if not isinstance(v, str) or len(v.strip()) > MAX_VALUE:
                raise ValueError(f"Macro {opt} must be a short string.")
    if "tags" in value:
        tags = value["tags"]
        if not isinstance(tags, list) or len(tags) > 6 or not all(
            isinstance(t, str) and t.strip() and len(t.strip()) <= 24 for t in tags
        ):
            raise ValueError("Macro tags must be up to 6 short labels.")


def check(value, req):
    if not isinstance(value, dict) or len(value) > MAX_ALIASES:
        raise ValueError("Keep custom voice commands to 20 entries or fewer.")
    for phrase, action in value.items():
        if not isinstance(phrase, str) or not phrase.strip() or len(phrase.strip()) > MAX_KEY:
            raise ValueError("Each custom voice command needs a trigger under 48 characters.")
        if isinstance(action, str):
            if not action.strip() or len(action.strip()) > MAX_VALUE:
                raise ValueError("Shorten your custom voice command.")
        elif isinstance(action, dict):
            _check_macro(action)
        else:
            raise ValueError("Each custom voice command needs a trigger and an action.")


hooks.request_field("voice_aliases", validate=check)


def format_macro(action) -> str:
    """Format either a plain alias string or a structured macro dict as readable text."""
    if isinstance(action, str):
        return plain_note(action)[:MAX_VALUE]
    if not isinstance(action, dict):
        return ""
    parts = []
    if action.get("steps"):
        steps = [plain_note(str(s))[:MAX_VALUE] for s in action["steps"] if str(s).strip()]
        if steps:
            parts.append(" -> ".join(steps))
    elif action.get("action"):
        parts.append(plain_note(str(action["action"]))[:MAX_VALUE])
    if action.get("conditions"):
        conds = [plain_note(str(c))[:MAX_VALUE] for c in action["conditions"] if str(c).strip()]
        if conds:
            parts.append("(if: " + "; ".join(conds) + ")")
    if action.get("next"):
        parts.append("then trigger: " + plain_note(str(action["next"]))[:MAX_KEY])
    return " ".join(p for p in parts if p)


def expand_macro(aliases, spoken_text: str) -> dict | None:
    """Match a spoken phrase against plain aliases or graph macros.

    Returns ``{"trigger", "steps", "conditions", "next"}`` on match, else None.
    Follows ``next`` links safely with cycle protection (max depth 4).
    """
    if not isinstance(aliases, dict) or not isinstance(spoken_text, str):
        return None
    norm = " ".join(spoken_text.lower().split())
    if not norm:
        return None
    lookup = {" ".join(str(k).lower().split()): (k, v) for k, v in aliases.items() if str(k).strip()}
    if norm not in lookup:
        return None
    seen: set[str] = set()
    steps: list[str] = []
    conditions: list[str] = []
    cur_key = norm
    first_trigger = lookup[norm][0]
    for _ in range(4):
        if cur_key in seen or cur_key not in lookup:
            break
        seen.add(cur_key)
        _, val = lookup[cur_key]
        if isinstance(val, str):
            steps.append(plain_note(val)[:MAX_VALUE])
            break
        if isinstance(val, dict):
            if val.get("conditions"):
                conditions.extend(plain_note(str(c))[:MAX_VALUE] for c in val["conditions"] if str(c).strip())
            if val.get("steps"):
                steps.extend(plain_note(str(s))[:MAX_VALUE] for s in val["steps"] if str(s).strip())
            elif val.get("action"):
                steps.append(plain_note(str(val["action"]))[:MAX_VALUE])
            nxt = val.get("next")
            if isinstance(nxt, str) and nxt.strip():
                cur_key = " ".join(nxt.lower().split())
                continue
        break
    return {
        "trigger": str(first_trigger),
        "steps": steps,
        "conditions": conditions,
    }


def alias_lines(aliases) -> list[str]:
    if not isinstance(aliases, dict) or not aliases:
        return []
    out = [HEADER]
    for phrase, action in aliases.items():
        k = plain_note(str(phrase))[:MAX_KEY]
        v = format_macro(action)
        if k and v:
            out.append(f'- When the user says "{k}", do: {v}')
    return out if len(out) > 1 else []


@hooks.memory_lines
def memory(ctx):
    if ctx.request.get("vendor") in ("controls", "fake") or not hasattr(ctx, "config"):
        return []
    return alias_lines(ctx.request.get("voice_aliases"))
