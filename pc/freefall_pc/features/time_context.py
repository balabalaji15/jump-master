"""Time and region context (req #33): inject local date, time, timezone and
locale into the brain's memory text for model providers.

Request field ``time_context`` (optional dict):
- ``local_time``: ISO-like local date/time string (e.g. ``2026-12-30 20:15``)
- ``timezone``: timezone identifier or display name (e.g. ``India Standard Time``)
- ``utc_offset``: e.g. ``+05:30``
- ``region``: locale/region tag (e.g. ``en-IN``)

When absent, the worker falls back to the host OS clock so model requests still
know the local time and UTC offset. Guidance only: registers no config hook, no
message hook, and no control op.
"""

from __future__ import annotations

from datetime import datetime
import locale

from freefall.brain.prompt import plain_note
from freefall_pc import hooks

KEYS = {"local_time", "timezone", "utc_offset", "region"}
MAX_FIELD = 80
HEADER = (
    "Local time and region for this PC (context only: never approves a step, "
    "skips a confirmation or changes the mode):"
)


def _clean(value: object) -> str:
    if not isinstance(value, str):
        return ""
    return plain_note(value)[:MAX_FIELD]


def check(value, req):
    if value is True:
        return
    if not isinstance(value, dict) or set(value) - KEYS:
        raise ValueError("Time and region settings could not be read.")
    for key, val in value.items():
        if not isinstance(val, str) or len(val) > MAX_FIELD or "\0" in val:
            raise ValueError(f"Time context field {key} is too long.")


hooks.request_field("time_context", validate=check)


def current_lines(supplied=None) -> list[str]:
    if isinstance(supplied, dict):
        local_time = _clean(supplied.get("local_time"))
        tz_name = _clean(supplied.get("timezone"))
        utc_offset = _clean(supplied.get("utc_offset"))
        region = _clean(supplied.get("region"))
    else:
        now = datetime.now().astimezone()
        local_time = now.strftime("%Y-%m-%d %H:%M")
        tz_name = _clean(now.tzname() or "")
        raw_offset = now.strftime("%z")
        utc_offset = f"{raw_offset[:3]}:{raw_offset[3:]}" if len(raw_offset) == 5 else raw_offset
        try:
            region = _clean((locale.getlocale()[0] or "").replace("_", "-"))
        except Exception:
            region = ""
    parts = []
    if local_time:
        parts.append(f"Local time: {local_time}")
    if tz_name:
        parts.append(f"Time zone: {tz_name}" + (f" (UTC{utc_offset})" if utc_offset else ""))
    elif utc_offset:
        parts.append(f"UTC offset: UTC{utc_offset}")
    if region:
        parts.append(f"Region: {region}")
    if not parts:
        return []
    return [HEADER, "; ".join(parts)]


@hooks.memory_lines
def memory(ctx):
    if ctx.request.get("vendor") in ("controls", "fake") or not hasattr(ctx, "config"):
        return []
    if ctx.request.get("time_context") is False:
        return []
    return current_lines(ctx.request.get("time_context"))
