"""Chronological daily activity log & recall (req #34).

Logs tasks started, target apps, outcomes, and summaries to encrypted daily
JSONL files under ``data_dir/memory/activity/<YYYY-MM-DD>.jsonl`` using
``local_crypto.seal_text`` / ``open_text``. Answers recall queries on demand
without sending anything to the network.
"""

from __future__ import annotations

import json
import os
import tempfile
import time
from datetime import datetime
from pathlib import Path

from freefall import local_crypto, local_file
from freefall.brain.prompt import plain_note
from freefall.redact import redact
from freefall_pc import events, hooks

MAX_PER_DAY = 300
MAX_SUMMARY = 200
SKIPPED_VENDORS = ("fake",)


def _root(config=None) -> Path:
    data_dir = getattr(config, "data_dir", "") or str(Path.home() / ".freefall")
    return Path(data_dir).expanduser() / "memory" / "activity"


def _day_path(root: Path, ts: float) -> Path:
    return root / (datetime.fromtimestamp(ts).strftime("%Y-%m-%d") + ".jsonl")


def append_activity(config, event_type: str, summary: str, *, app: str = "", mode: str = "", now: float | None = None) -> None:
    ts = time.time() if now is None else float(now)
    root = _root(config)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = _day_path(root, ts)
    lock = root / (path.stem + ".lock")
    record = {
        "ts": ts,
        "event": plain_note(event_type)[:32],
        "app": plain_note(app)[:64],
        "mode": plain_note(mode)[:24],
        "summary": plain_note(redact(summary))[:MAX_SUMMARY],
    }
    encoded = local_crypto.seal_text(json.dumps(record, ensure_ascii=False)) + "\n"
    with local_file.exclusive(lock, ValueError, "activity log locked"):
        existing = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
        if len(existing) >= MAX_PER_DAY:
            lines = [*existing[-(MAX_PER_DAY - 1) :], encoded.strip()]
            fd, tmp = tempfile.mkstemp(dir=root, prefix=path.stem + ".", suffix=".tmp")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    fh.write("\n".join(lines) + "\n")
                local_file.while_shared(lambda: os.replace(tmp, path))
            except BaseException:
                Path(tmp).unlink(missing_ok=True)
                raise
        else:
            fd = os.open(path, os.O_CREAT | os.O_WRONLY | os.O_APPEND, 0o600)
            try:
                os.write(fd, encoded.encode("utf-8"))
            finally:
                os.close(fd)


def recent_activity(config, limit: int = 20) -> list[dict]:
    root = _root(config)
    if not root.is_dir() or limit <= 0:
        return []
    out: list[dict] = []
    for path in sorted(root.glob("*.jsonl"), reverse=True):
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for line in reversed(lines):
            try:
                out.append(json.loads(local_crypto.open_text(line)))
            except ValueError:
                continue
            if len(out) >= limit:
                return list(reversed(out))
    return list(reversed(out))


@hooks.on_start
def task_started(ctx):
    if ctx.request.get("vendor") in SKIPPED_VENDORS or getattr(ctx, "config", None) is None:
        return
    try:
        append_activity(
            ctx.config,
            "start",
            str(ctx.request.get("task", "")),
            app=str(ctx.request.get("app", "")),
            mode=str(ctx.request.get("mode", "")),
        )
    except Exception as exc:  # noqa: BLE001
        events.log("activity log: " + repr(exc)[:160])


@hooks.on_end
def task_ended(ctx, outcome):
    if ctx.request.get("vendor") in SKIPPED_VENDORS or getattr(ctx, "config", None) is None:
        return
    try:
        append_activity(
            ctx.config,
            str(outcome),
            str(ctx.request.get("task", "")),
            app=str(ctx.request.get("app", "")),
            mode=str(ctx.request.get("mode", "")),
        )
    except Exception as exc:  # noqa: BLE001
        events.log("activity log: " + repr(exc)[:160])
