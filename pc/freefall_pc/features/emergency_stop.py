"""Emergency stop voice phrase: immediately halt Live voice or a running task.

Request field ``emergency_stop``: a short custom phrase (2 to 60 characters)
chosen by the person in Settings. When Live voice hears that phrase (partial or
final user transcript), this feature calls ``ctx.stop()`` at once so everything
halts alongside the built-in Esc twice shortcut.
"""

from __future__ import annotations

import re

from freefall_pc import hooks

MAX_LEN = 60
_PUNCT_RE = re.compile(r"[^\w\s'-]+")


def normalize_phrase(text: object) -> str:
    if not isinstance(text, str):
        return ""
    cleaned = _PUNCT_RE.sub(" ", text.replace("\u2019", "'").lower())
    return " ".join(cleaned.split()).strip(" '-")


def matches_emergency_stop(spoken: object, phrase: str) -> bool:
    """True when ``spoken`` contains the full normalized emergency ``phrase``."""
    target = normalize_phrase(phrase)
    if not target:
        return False
    heard = normalize_phrase(spoken)
    if not heard:
        return False
    return f" {target} " in f" {heard} "


def check(value, req):
    if not isinstance(value, str):
        raise ValueError("Keep the emergency stop phrase under 60 characters.")
    norm = normalize_phrase(value)
    if len(norm) < 2 or len(value.strip()) > MAX_LEN or "\0" in value:
        raise ValueError("Use a short emergency stop phrase from 2 to 60 characters.")


hooks.request_field("emergency_stop", validate=check)


@hooks.on_start
def start(ctx):
    phrase = ctx.request.get("emergency_stop")
    if isinstance(phrase, str) and normalize_phrase(phrase):
        ctx.state["emergency_stop"] = normalize_phrase(phrase)


@hooks.on_brain_message("live.transcript")
def watch_transcript(ctx, event):
    phrase = ctx.state.get("emergency_stop")
    if not phrase or ctx.stopping:
        return None
    data = event.get("data") or {}
    if data.get("role") != "user":
        return None
    if matches_emergency_stop(data.get("text"), phrase):
        ctx.emit("stopped", "Stopped by your emergency voice phrase.")
        ctx.stop()
        return hooks.DROP
    return None
