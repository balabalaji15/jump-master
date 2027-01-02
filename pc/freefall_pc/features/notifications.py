"""Intelligent focus-aware notification manager (req #44).

Filters and prioritizes alerts (``critical``, ``high``, ``normal``, ``low``)
according to the user's current focus mode so low-priority noise stays quiet
during deep work or meetings.
"""

from __future__ import annotations

import json

from freefall_pc import hooks

RANK = {"low": 0, "normal": 1, "high": 2, "critical": 3}
MIN_RANK_BY_MODE = {
    "normal": 0,
    "focus": 1,
    "deep_work": 2,
    "meeting": 3,
}


def filter_notifications(items: list[dict], focus_mode: str = "normal") -> list[dict]:
    threshold = MIN_RANK_BY_MODE.get((focus_mode or "normal").lower(), 0)
    kept = []
    for item in items or []:
        if not isinstance(item, dict):
            continue
        prio = str(item.get("priority", "normal")).lower()
        if RANK.get(prio, 1) >= threshold:
            kept.append(item)
    return sorted(kept, key=lambda x: RANK.get(str(x.get("priority", "normal")).lower(), 1), reverse=True)


@hooks.settings_query("filter_notifications")
def query_filter(args):
    if not args:
        raise ValueError("Provide notifications as JSON.")
    items = json.loads(args[0])
    mode = args[1] if len(args) > 1 else "normal"
    return {"focus_mode": mode, "items": filter_notifications(items, mode)}
