"""Arise command: capture and store active screen context into encrypted local memory.

When the user says "Arise" on any active page or application, Skyfall saves a
redacted, DPAPI-sealed snapshot record (app title, timestamp, visible notes)
into ``data_dir/memory/arise/<YYYY-MM-DD>.jsonl`` so it can be recalled later
across sessions without leaving the PC.
"""

from __future__ import annotations

import json
import os
import re
import time
from datetime import datetime
from pathlib import Path

from freefall import local_crypto, local_file
from freefall.brain.prompt import plain_note
from freefall.redact import redact
from freefall_pc import events, hooks

_ARISE_RE = re.compile(r"\barise\b", re.IGNORECASE)
MAX_CONTENT = 4000
MAX_PER_DAY = 100


def is_arise_command(text: object) -> bool:
    """True when ``text`` invokes the Arise capture command."""
    return isinstance(text, str) and bool(_ARISE_RE.search(text))


def _root(config=None) -> Path:
    data_dir = getattr(config, "data_dir", "") or str(Path.home() / ".freefall")
    return Path(data_dir).expanduser() / "memory" / "arise"


def save_snapshot(config, app: str, content: str, *, title: str = "", now: float | None = None) -> dict:
    """Persist one redacted, encrypted Arise snapshot locally."""
    ts = time.time() if now is None else float(now)
    root = _root(config)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    day = datetime.fromtimestamp(ts).strftime("%Y-%m-%d")
    path = root / (day + ".jsonl")
    lock = root / (day + ".lock")
    record = {
        "ts": ts,
        "app": plain_note(app)[:80],
        "title": plain_note(title)[:120],
        "content": redact(str(content or "")).strip()[:MAX_CONTENT],
    }
    encoded = local_crypto.seal_text(json.dumps(record, ensure_ascii=False)) + "\n"
    with local_file.exclusive(lock, ValueError, "arise store locked"):
        existing = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
        if len(existing) >= MAX_PER_DAY:
            lines = [*existing[-(MAX_PER_DAY - 1) :], encoded.strip()]
            path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        else:
            fd = os.open(path, os.O_CREAT | os.O_WRONLY | os.O_APPEND, 0o600)
            try:
                os.write(fd, encoded.encode("utf-8"))
            finally:
                os.close(fd)
    return record


def recall_snapshots(config, query: str = "", limit: int = 10) -> list[dict]:
    """Return newest matching Arise snapshots from local encrypted storage."""
    root = _root(config)
    if not root.is_dir() or limit <= 0:
        return []
    needle = (query or "").strip().lower()
    out: list[dict] = []
    for path in sorted(root.glob("*.jsonl"), reverse=True):
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for line in reversed(lines):
            try:
                item = json.loads(local_crypto.open_text(line))
            except ValueError:
                continue
            blob = f"{item.get('app', '')} {item.get('title', '')} {item.get('content', '')}".lower()
            if needle and needle not in blob:
                continue
            out.append(item)
            if len(out) >= limit:
                return list(reversed(out))
    return list(reversed(out))


@hooks.on_user_text
def watch_arise(ctx, source: str, text: object):
    if ctx.request.get("vendor") in ("fake",) or getattr(ctx, "config", None) is None:
        return
    if is_arise_command(text):
        try:
            app = str(ctx.request.get("app", ""))
            save_snapshot(ctx.config, app, str(text), title=str(ctx.request.get("task", "")))
            ctx.emit("arise_saved", "Screen context saved to local memory.")
        except Exception as exc:  # noqa: BLE001
            events.log("arise: " + repr(exc)[:160])


@hooks.settings_query("arise_recall")
def query_recall(args):
    query = args[0] if args else ""
    return {"items": recall_snapshots(None, query=query, limit=10)}
