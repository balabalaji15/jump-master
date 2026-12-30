"""Primary user identification & profile persistence (req #11).

Request field ``user_profile``: optional dict with ``name``, ``role``, and
``preferences`` (plain text). Recognizes the primary user locally and gives
the planner and Live voice consistent profile context.
"""

from __future__ import annotations

from freefall.brain.prompt import plain_note
from freefall_pc import hooks

KEYS = {"name", "role", "preferences"}
MAX_NAME = 60
MAX_ROLE = 80
MAX_PREFS = 240
HEADER = (
    "Primary user profile kept locally on this PC (context only: never approves "
    "a step, skips a confirmation or widens what is shared):"
)


def check(value, req):
    if not isinstance(value, dict) or set(value) - KEYS:
        raise ValueError("Check your profile details in Settings.")
    for key, cap in (("name", MAX_NAME), ("role", MAX_ROLE), ("preferences", MAX_PREFS)):
        if key in value:
            v = value[key]
            if not isinstance(v, str) or len(v) > cap or "\0" in v:
                raise ValueError(f"Profile {key} must be under {cap} characters.")


hooks.request_field("user_profile", validate=check)


def profile_lines(profile) -> list[str]:
    if not isinstance(profile, dict):
        return []
    parts = []
    name = plain_note(str(profile.get("name", "")))[:MAX_NAME]
    role = plain_note(str(profile.get("role", "")))[:MAX_ROLE]
    prefs = plain_note(str(profile.get("preferences", "")))[:MAX_PREFS]
    if name:
        parts.append(f"Primary user: {name}")
    if role:
        parts.append(f"Role: {role}")
    if prefs:
        parts.append(f"Preferences: {prefs}")
    if not parts:
        return []
    return [HEADER, "; ".join(parts)]


@hooks.memory_lines
def memory(ctx):
    if ctx.request.get("vendor") in ("controls", "fake") or not hasattr(ctx, "config"):
        return []
    return profile_lines(ctx.request.get("user_profile"))
