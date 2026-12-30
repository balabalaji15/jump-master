"""Conversation memory kept on the local disk, one JSONL file per day.

Everything the person says to Skyfall (typed tasks and Live speech) and
what Skyfall answers is saved as short plain-text entries under
``data_dir/memory/conversations/<YYYY-MM-DD>.jsonl``. The files are local
only: no network, no database, no telemetry. Secrets that look like keys or
passwords are redacted before they are written.

Each day is its own file (bounded to MAX_PER_DAY entries), so one damaged day
never hides another. Writes take that day's lock, append one line, and when a
day is full rewrite only that day atomically. Readers skip malformed lines and
files, so a half-written line or a hand-edited file cannot stop Skyfall.

The saved entries are also suitable as local training examples for response
style: the worker's conversation_memory feature reads the newest entries back
and gives them to the model as untrusted examples of how the person talks and
how Skyfall replied (in-context learning; the model weights never change).
"""

from __future__ import annotations

import json
import math
import os
import re
import secrets
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from . import local_crypto, local_file
from .redact import redact

CONVERSATION_DIR = "conversations"
DAY_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
ENTRY_VERSION = 1
ROLES = ("user", "assistant")

MAX_ENTRY_CHARS = 2000
MAX_SOURCE_CHARS = 32
MAX_PER_DAY = 300
MAX_RECENT = 200


class ConversationStoreError(ValueError):
    """A role, text or file the conversation store cannot accept or read."""


def clean_text(text: object) -> str:
    """One line of printable, redacted text, or ConversationStoreError."""
    if not isinstance(text, str):
        raise ConversationStoreError("a conversation entry is plain text")
    text = redact(text)
    text = "".join(c if c.isprintable() else " " for c in text)
    text = " ".join(text.split())
    if not text:
        raise ConversationStoreError("a conversation entry cannot be empty")
    return text[:MAX_ENTRY_CHARS]


def _day_for(ts: float) -> str:
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d")


@dataclass(frozen=True)
class ConversationEntry:
    """One saved thing the person or Skyfall said."""

    id: str
    ts: float
    role: str
    text: str
    source: str = ""

    def as_dict(self) -> dict:
        return {
            "version": ENTRY_VERSION,
            "id": self.id,
            "ts": self.ts,
            "role": self.role,
            "source": self.source,
            "text": self.text,
        }


class ConversationStore:
    """Daily local conversation logs in ``<root>`` (one file per day)."""

    def __init__(self, root: str | Path):
        self.root = Path(root).expanduser()

    @classmethod
    def in_data_dir(cls, data_dir: str | Path) -> ConversationStore:
        return cls(Path(data_dir).expanduser() / "memory" / CONVERSATION_DIR)

    # ----------------------------------------------------------------- paths
    def day_path(self, day: str) -> Path:
        if not isinstance(day, str) or not DAY_RE.fullmatch(day):
            raise ConversationStoreError("conversation day files are named YYYY-MM-DD")
        return self.root / (day + ".jsonl")

    def _lock_path(self, day: str) -> Path:
        return self.root / (day + ".lock")

    def _day_files(self) -> list[Path]:
        if not self.root.is_dir():
            return []
        out = []
        for path in self.root.glob("*.jsonl"):
            if DAY_RE.fullmatch(path.stem) and path.is_file():
                out.append(path)
        return sorted(out, key=lambda p: p.stem, reverse=True)

    # ------------------------------------------------------------------ read
    def _parse_entry(self, raw: object) -> ConversationEntry | None:
        if not isinstance(raw, dict):
            return None
        role, text = raw.get("role"), raw.get("text")
        ts = raw.get("ts")
        if role not in ROLES or not isinstance(text, str) or not text.strip():
            return None
        if type(ts) not in (int, float) or not math.isfinite(ts) or ts < 0:
            return None
        source = raw.get("source") if isinstance(raw.get("source"), str) else ""
        source = source[:MAX_SOURCE_CHARS]
        entry_id = raw.get("id") if isinstance(raw.get("id"), str) else ""
        entry_id = entry_id[:64]
        text = "".join(c if c.isprintable() else " " for c in text)
        text = " ".join(text.split())[:MAX_ENTRY_CHARS]
        if not text:
            return None
        return ConversationEntry(entry_id, float(ts), role, text, source)

    def _read_file(self, path: Path) -> list[ConversationEntry]:
        try:
            data = path.read_text(encoding="utf-8")
        except (OSError, ValueError):
            return []
        out = []
        for line in data.splitlines():
            try:
                raw = json.loads(local_crypto.open_text(line))
            except ValueError:
                continue  # a half-written or hand-edited line never hides the rest
            entry = self._parse_entry(raw)
            if entry is not None:
                out.append(entry)
        return out

    def entries(self, day: str) -> list[ConversationEntry]:
        """Every readable entry saved for one YYYY-MM-DD day, oldest first."""
        path = self.day_path(day)
        if not path.is_file():
            return []
        return self._read_file(path)

    def recent(self, limit: int = 40) -> list[ConversationEntry]:
        """The newest `limit` readable entries across days, oldest first."""
        if type(limit) is not int or not 0 <= limit <= MAX_RECENT:
            raise ConversationStoreError(f"limit is 0 to {MAX_RECENT}")
        if limit == 0:
            return []
        newest: list[ConversationEntry] = []
        for path in self._day_files():
            day_entries = self._read_file(path)
            for entry in reversed(day_entries):
                newest.append(entry)
                if len(newest) >= limit:
                    return list(reversed(newest))
        return list(reversed(newest))

    # ----------------------------------------------------------------- write
    def _write_file(self, day: str, entries: list[ConversationEntry]) -> None:
        """Replace one day's file atomically; caller holds that day's lock."""
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.root, prefix=day + ".", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:  # mkstemp makes it 0600
                for entry in entries:
                    fh.write(local_crypto.seal_text(json.dumps(entry.as_dict(), ensure_ascii=False)) + "\n")
            local_file.while_shared(lambda: os.replace(tmp, self.day_path(day)))
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise

    def append(self, role: str, text: object, source: str = "", *, now: float | None = None) -> ConversationEntry:
        """Save one utterance in its day's file, independently of every other day."""
        if role not in ROLES:
            raise ConversationStoreError("a conversation role is user or assistant")
        if not isinstance(source, str):
            raise ConversationStoreError("a conversation source is plain text")
        source = "".join(c if c.isprintable() else " " for c in source).strip()[:MAX_SOURCE_CHARS]
        text = clean_text(text)
        ts = time.time() if now is None else now
        if type(ts) not in (int, float) or not math.isfinite(ts) or ts < 0:
            raise ConversationStoreError("a conversation time is a positive number")
        ts = float(ts)
        day = _day_for(ts)
        entry = ConversationEntry(secrets.token_hex(8), ts, role, text, source)
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        with local_file.exclusive(
            self._lock_path(day),
            ConversationStoreError,
            "another program kept the conversation memory locked; try again",
            fcntl_module=local_file.fcntl,
            msvcrt_module=local_file.msvcrt,
            wait=local_file.LOCK_WAIT_S,
        ):
            path = self.day_path(day)
            existing = self._read_file(path) if path.exists() else []
            if len(existing) >= MAX_PER_DAY:
                self._write_file(day, [*existing[-(MAX_PER_DAY - 1) :], entry])
            else:
                data = (local_crypto.seal_text(json.dumps(entry.as_dict(), ensure_ascii=False)) + "\n").encode("utf-8")
                fd = os.open(path, os.O_CREAT | os.O_WRONLY | os.O_APPEND, 0o600)
                try:
                    view = memoryview(data)
                    while view:
                        written = os.write(fd, view)
                        view = view[written:]
                finally:
                    os.close(fd)
        return entry

    def clear(self) -> int:
        """Forget every saved conversation entry; returns how many were removed."""
        removed = 0
        for path in self._day_files():
            day = path.stem
            try:
                with local_file.exclusive(
                    self._lock_path(day),
                    ConversationStoreError,
                    "another program kept the conversation memory locked; try again",
                    fcntl_module=local_file.fcntl,
                    msvcrt_module=local_file.msvcrt,
                    wait=local_file.LOCK_WAIT_S,
                ):
                    removed += len(self._read_file(path))
                    local_file.while_shared(lambda p=path: p.unlink(missing_ok=True))
            except (ConversationStoreError, OSError):
                continue
        for lock in self.root.glob("*.lock"):
            try:
                lock.unlink()
            except OSError:
                pass
        return removed
