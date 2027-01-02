"""Dynamic interactive widget specification generator (req #8).

Produces validated, safe JSON widget specs (metric, checklist, progress, table,
alert) for on-the-fly rendering inside the Skyfall UI.
"""

from __future__ import annotations

import json

from freefall_pc import hooks

ALLOWED_KINDS = ("metric", "checklist", "progress", "table", "alert")


def build_widget(kind: str, title: str, data: dict | None = None) -> dict:
    kind = (kind or "").strip().lower()
    if kind not in ALLOWED_KINDS:
        raise ValueError(f"Unsupported widget kind: {kind}")
    clean_title = " ".join(str(title or "").split())[:80]
    if not clean_title:
        raise ValueError("Widget title is required.")
    payload = dict(data) if isinstance(data, dict) else {}
    return {"kind": kind, "title": clean_title, "data": payload}


@hooks.settings_query("build_widget")
def query_widget(args):
    if len(args) < 2:
        raise ValueError("Provide widget kind and title.")
    data = json.loads(args[2]) if len(args) > 2 else {}
    return {"widget": build_widget(args[0], args[1], data)}
