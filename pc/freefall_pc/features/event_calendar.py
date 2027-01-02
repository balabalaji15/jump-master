"""Global event and observance context awareness (req #66).

Recognizes major fixed-date global observances and seasonal events so Skyfall
can adapt proactive greetings and reminders naturally.
"""

from __future__ import annotations

from datetime import date

from freefall_pc import hooks

OBSERVANCES = {
    (1, 1): "New Year's Day",
    (1, 26): "Republic Day (India)",
    (5, 1): "International Workers' Day",
    (8, 15): "Independence Day (India)",
    (10, 2): "Gandhi Jayanti",
    (12, 25): "Christmas Day",
    (12, 31): "New Year's Eve",
}


def observance_for(day: date | None = None) -> str | None:
    d = date.today() if day is None else day
    return OBSERVANCES.get((d.month, d.day))


@hooks.memory_lines
def memory(ctx):
    if ctx.request.get("vendor") in ("controls", "fake"):
        return []
    event = observance_for()
    if not event:
        return []
    return [f"Today is {event}. Keep tone warm and context-aware when relevant."]
