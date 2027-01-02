"""Dynamic interactive widget specification generator & live display (req #8).

Produces validated, safe JSON widget specs (metric, checklist, progress, table,
alert) and emits ``widget_show`` events so Skyfall displays the widget directly
in front of the user on screen (``pc/features/DynamicWidgetOverlay.cs``).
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


import re

_WIDGET_RE = re.compile(r"\b(?:show|create|open|build|display)\s+(?:a\s+)?(?:live\s+|dynamic\s+)?widget\b", re.IGNORECASE)


def _auto_emit_widget(ctx, text: str) -> None:
    if not _WIDGET_RE.search(text or ""):
        return
    title = " ".join(text.strip().split())[:60]
    spec = build_widget("metric", title, {"status": "Active", "app": str(ctx.request.get("app", "Desktop"))})
    ctx.emit("widget_show", spec["title"], widget=spec)


@hooks.on_op("show_widget")
def op_show_widget(ctx, msg):
    spec = build_widget(str(msg.get("kind", "")), str(msg.get("title", "")), msg.get("data"))
    ctx.emit("widget_show", spec["title"], widget=spec)


@hooks.on_user_text
def watch_widget_text(ctx, source: str, text: object):
    if ctx.request.get("vendor") not in ("fake",) and isinstance(text, str):
        _auto_emit_widget(ctx, text)


@hooks.on_brain_message("live.transcript")
def watch_widget_live(ctx, event):
    data = event.get("data") or {}
    if data.get("role") == "user" and data.get("final") is True:
        _auto_emit_widget(ctx, str(data.get("text") or ""))
    return None


@hooks.settings_query("build_widget")
def query_widget(args):
    if len(args) < 2:
        raise ValueError("Provide widget kind and title.")
    data = json.loads(args[2]) if len(args) > 2 else {}
    return {"widget": build_widget(args[0], args[1], data)}
