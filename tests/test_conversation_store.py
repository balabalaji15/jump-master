"""Local conversation memory: one redacted JSONL file per day, independently."""

import json
import math
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import pytest

from freefall import conversation_store, local_file
from freefall.cli import main
from freefall.conversation_store import (
    MAX_ENTRY_CHARS,
    ConversationStore,
    ConversationStoreError,
)

DAY1 = "2026-12-28"
DAY2 = "2026-12-29"


def ts(day, hour=12):
    year, month, date = (int(part) for part in day.split("-"))
    return datetime(year, month, date, hour).timestamp()


@pytest.fixture
def store(tmp_path):
    return ConversationStore(tmp_path / "conversations")


# ------------------------------------------------------------------ daily files
def test_days_are_separate_files_and_each_persists_independently(tmp_path):
    store = ConversationStore.in_data_dir(tmp_path / "data")
    first = store.append("user", "Open the report", "task", now=ts(DAY1))
    reply = store.append("assistant", "Opening it now.", "say", now=ts(DAY1, 12))
    second = store.append("user", "Make it shorter", "task", now=ts(DAY2))

    assert sorted(p.name for p in store.root.glob("*.jsonl")) == [DAY1 + ".jsonl", DAY2 + ".jsonl"]
    assert [e.text for e in store.entries(DAY1)] == ["Open the report", "Opening it now."]
    assert [e.text for e in store.entries(DAY2)] == ["Make it shorter"]
    assert first.role == "user" and reply.role == "assistant" and second.source == "task"

    # A fresh store (another process, or a restart) reads the same files back.
    fresh = ConversationStore(store.root)
    assert [e.text for e in fresh.recent(10)] == ["Open the report", "Opening it now.", "Make it shorter"]


def test_recent_returns_the_newest_entries_oldest_first_across_days(tmp_path):
    store = ConversationStore(tmp_path / "conversations")
    for n in range(3):
        store.append("user", f"day one {n}", now=ts(DAY1, 9 + n))
    for n in range(3):
        store.append("user", f"day two {n}", now=ts(DAY2, 9 + n))

    assert [e.text for e in store.recent(3)] == ["day two 0", "day two 1", "day two 2"]
    assert [e.text for e in store.recent(4)] == ["day one 2", "day two 0", "day two 1", "day two 2"]
    assert [e.text for e in store.recent(10)][-1] == "day two 2"
    assert store.recent(0) == []
    assert store.entries("2026-12-27") == []


# ------------------------------------------------------------------ cleaning
def test_entries_are_single_line_control_free_and_redacted(store):
    entry = store.append(
        "user",
        "line one\nline two\twith\x00control and Bearer abcdefghijklmnop and https://alice:supersecret@example.com/x",
        now=ts(DAY1),
    )
    assert "\n" not in entry.text and "\t" not in entry.text and "\x00" not in entry.text
    assert "abcdefghijklmnop" not in entry.text and "supersecret" not in entry.text
    assert "[redacted]" in entry.text
    assert "line one line two with control" in entry.text


def test_long_entries_are_capped_and_blank_entries_refused(store):
    entry = store.append("assistant", "x" * (MAX_ENTRY_CHARS + 500), now=ts(DAY1))
    assert len(entry.text) == MAX_ENTRY_CHARS
    for text in ("", "   \n\t ", None, 7, ["hi"]):
        with pytest.raises(ConversationStoreError):
            store.append("user", text, now=ts(DAY1))
    for role in ("system", "", "bot", None):
        with pytest.raises(ConversationStoreError):
            store.append(role, "hello", now=ts(DAY1))
    assert len(store.entries(DAY1)) == 1


def test_invalid_times_and_sources_are_refused(store):
    for when in (-1, math.nan, math.inf, True, "now"):
        with pytest.raises(ConversationStoreError):
            store.append("user", "hello", now=when)
    with pytest.raises(ConversationStoreError):
        store.append("user", "hello", source=5, now=ts(DAY1))


def test_day_names_cannot_escape_the_store_folder(store):
    for day in ("../2026-12-28", "2026-1-1", "2026-12-28/../x", "today", "", 20261228):
        with pytest.raises(ConversationStoreError):
            store.day_path(day)
    for limit in (-1, 201, True, "5", 1.5):
        with pytest.raises(ConversationStoreError):
            store.recent(limit)


# ------------------------------------------------------------------ sizes and damage
def test_a_full_day_keeps_its_newest_entries_and_leaves_other_days_alone(store, monkeypatch):
    monkeypatch.setattr(conversation_store, "MAX_PER_DAY", 4)
    store.append("user", "other day", now=ts(DAY1))
    before = store.day_path(DAY1).read_bytes()
    for n in range(6):
        store.append("user", f"message {n}", now=ts(DAY2))
    assert [e.text for e in store.entries(DAY2)] == ["message 2", "message 3", "message 4", "message 5"]
    assert store.day_path(DAY1).read_bytes() == before
    assert not list(store.root.glob("*.tmp"))


def test_damaged_lines_and_files_never_hide_the_readable_entries(store):
    store.root.mkdir(parents=True)
    lines = [
        "not json at all",
        json.dumps({"role": "user", "text": "kept one", "ts": ts(DAY1)}),
        json.dumps({"role": "robot", "text": "bad role", "ts": ts(DAY1)}),
        json.dumps({"role": "user", "text": "   ", "ts": ts(DAY1)}),
        json.dumps({"role": "user", "text": "bool time", "ts": True}),
        "[]",
        json.dumps({"role": "assistant", "text": "kept two", "ts": ts(DAY1, 13)}),
    ]
    store.day_path(DAY1).write_text("\n".join(lines) + "\n", encoding="utf-8")
    store.day_path(DAY2).write_bytes(b"\xff\xfe\x00 not utf-8")
    (store.root / "notes.txt").write_text("keep me", encoding="utf-8")
    (store.root / "bad-name.jsonl").write_text("ignored", encoding="utf-8")

    assert [e.text for e in store.entries(DAY1)] == ["kept one", "kept two"]
    assert store.entries(DAY2) == []
    assert [e.text for e in store.recent(10)] == ["kept one", "kept two"]

    # A normal append still works beside the damaged lines.
    store.append("user", "new one", now=ts(DAY1, 14))
    assert [e.text for e in store.entries(DAY1)] == ["kept one", "kept two", "new one"]


def test_clear_removes_every_day_file_and_reports_the_count(store):
    store.append("user", "one", now=ts(DAY1))
    store.append("assistant", "two", now=ts(DAY1))
    store.append("user", "three", now=ts(DAY2))
    (store.root / "notes.txt").write_text("keep me", encoding="utf-8")

    assert store.clear() == 3
    assert not list(store.root.glob("*.jsonl"))
    assert (store.root / "notes.txt").read_text(encoding="utf-8") == "keep me"
    assert store.recent(10) == []
    assert store.clear() == 0


# ------------------------------------------------------------------ concurrency and permissions
def test_parallel_writers_to_one_day_keep_every_entry_and_no_temp_files(store):
    when = ts(DAY1)

    def write(i):
        ConversationStore(store.root).append("user", f"message {i}", now=when)

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(write, range(12)))
    entries = store.entries(DAY1)
    assert sorted(e.text for e in entries) == sorted(f"message {i}" for i in range(12))
    assert len({e.id for e in entries}) == 12
    assert not list(store.root.glob("*.tmp"))


def test_locking_one_day_never_blocks_another_day(store):
    with local_file.exclusive(
        store._lock_path(DAY1),
        ConversationStoreError,
        "locked",
        fcntl_module=local_file.fcntl,
        msvcrt_module=local_file.msvcrt,
        wait=local_file.LOCK_WAIT_S,
    ):
        assert store.append("user", "today", now=ts(DAY2)).text == "today"
    assert store.append("user", "yesterday", now=ts(DAY1)).text == "yesterday"


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX permission bits")
def test_conversation_files_are_owner_only(store):
    store.append("user", "private", now=ts(DAY1))
    assert store.day_path(DAY1).stat().st_mode & 0o777 == 0o600
    assert store.root.stat().st_mode & 0o777 == 0o700


# ------------------------------------------------------------------------ CLI
@pytest.fixture
def cli(tmp_path, capsys):
    cfg = tmp_path / "config.toml"
    data = tmp_path / "data"
    cfg.write_text(f"data_dir = '{data}'\n", encoding="utf-8")
    chats = ConversationStore.in_data_dir(data)

    def run(*argv):
        code = main(["memory", "--config", str(cfg), *argv])
        out = capsys.readouterr()
        return code, out.out, out.err

    return run, chats


def test_cli_lists_saved_chats_and_clears_them(cli):
    run, chats = cli
    assert run("chats")[0] == 0
    assert "no saved chats yet" in run("chats")[1]

    chats.append("user", "Use short replies", "task", now=ts(DAY1))
    chats.append("assistant", "Done.", "say", now=ts(DAY1))
    chats.append("user", "Next task", "task", now=ts(DAY2))

    code, out, _ = run("chats", "--limit", "2")
    assert code == 0
    assert "User (task): Use short replies" not in out
    assert "Jump Master (say): Done." in out and "User (task): Next task" in out
    assert "2 newest saved chat entries" in out and str(chats.root) in out

    code, out, _ = run("chats", "--clear")
    assert code == 0 and "removed 3 saved chat entries" in out
    assert run("chats")[1].startswith("no saved chats yet")


def test_cli_reports_an_invalid_chat_limit(cli):
    run, _ = cli
    code, _, err = run("chats", "--limit", "-1")
    assert code == 2 and "error:" in err
