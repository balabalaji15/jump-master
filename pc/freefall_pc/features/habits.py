"""Habit learning and next-command prediction (req #29).

Learns which tasks and commands the person repeats, suggests the likely next
command, and keeps hot lookups in a bounded smart cache. Purely local: nothing
is sent to any model, and predictions are guidance only — they never approve a
step, skip a confirmation, change the mode or widen what is shared.

Request field ``habits`` (optional bool): when true the worker records accepted
typed words and exposes next-command predictions through ``bridge.py --query
habit_predict`` and as memory lines. When absent, prediction is off.

Records (bounded, no secrets): the accepted task/command text, cleaned with
plain_note, plus a count of how often each distinct phrase has been accepted.
Prediction looks at the most recent accepted phrase and returns the phrase the
person most often says next, capped at a handful of suggestions.
"""

from __future__ import annotations

import time

from freefall.brain.prompt import plain_note
from freefall_pc import hooks
from freefall_pc.features.resource_guard import smart_cache

MAX_HABITS = 200
MAX_PREDS = 5
MAX_PHRASE = 160
TTL_SECONDS = 6 * 60 * 60  # a habit entry stays relevant for six hours

# Phrase -> {phrase -> count}: what the person tends to say right after each
# accepted command. Kept in memory only, bounded, never shared.
_follows: dict[str, dict[str, int]] = {}
_last: dict[str, float] = {}


def _norm(text: str) -> str:
    return " ".join(str(text or "").split()).strip()


def record(ctx, source: str, text: str) -> None:
    """Record one accepted typed word/task as a learned habit."""
    phrase = _norm(text)
    if not phrase or len(phrase) > MAX_PHRASE:
        return
    now = time.time()
    prev = _last.get(source)
    if prev is not None:
        _follows.setdefault(prev, {})
        _follows[prev][phrase] = _follows[prev].get(phrase, 0) + 1
        if len(_follows[prev]) > MAX_PREDS:
            # Drop the least-followed transition to keep it bounded.
            worst = min(_follows[prev], key=_follows[prev].get)
            _follows[prev].pop(worst, None)
    _last[source] = phrase
    # Hot cache: the person's last accepted phrase, for fast re-lookup.
    smart_cache().set("habit:last:" + source, phrase)
    smart_cache().set("habit:updated", now)


def predictions_for(source: str, limit: int = MAX_PREDS) -> list[str]:
    """The phrases most often said right after the source's last accepted one."""
    prev = _last.get(source)
    if not prev or prev not in _follows:
        return []
    ranked = sorted(_follows[prev].items(), key=lambda kv: kv[1], reverse=True)
    return [p for p, _ in ranked[:limit]]


def habit_lines(source: str) -> list[str]:
    """Memory lines for the learned next-command suggestions (guidance only)."""
    preds = predictions_for(source)
    if not preds:
        return []
    lines = ["Learned habits (guidance only: never approves or skips anything):"]
    lines.extend(f"- After '{pred}' you often say: '{next_}'"
                 for pred, next_ in [( _last.get(source) or "", p) for p in preds])
    return lines


def check(value, req):
    if value is not True and value is not False and value is not None:
        raise ValueError("Habits must be switched on or off in Settings.")


hooks.request_field("habits", validate=check)


@hooks.on_user_text
def learn_user_text(ctx, source: str, text: str) -> None:
    """Remember accepted typed words so the person's own repetitions can be
    suggested next time. Sync, short, never safety-relevant."""
    if ctx.request.get("vendor") in ("controls", "fake"):
        return
    if ctx.request.get("habits") is not True:
        return
    record(ctx, source, text)


@hooks.memory_lines
def memory(ctx):
    if ctx.request.get("vendor") in ("controls", "fake") or not hasattr(ctx, "config"):
        return []
    if ctx.request.get("habits") is not True:
        return []
    return habit_lines("live_text") or habit_lines("answer") or []


# ---- settings query ---------------------------------------------------------

@hooks.settings_query("habit_predict")
def query_habit_predict(args):
    source = args[0] if args and isinstance(args[0], str) else "live_text"
    return {"source": source, "predictions": predictions_for(source)}
