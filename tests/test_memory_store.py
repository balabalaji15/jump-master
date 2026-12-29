"""Local sectioned agent memory: one independent file per section."""

import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import pytest

from freefall import local_file
from freefall.cli import main
from freefall.memory_store import (
    MAX_LINE_CHARS,
    MAX_LINES,
    MAX_SECTION_CHARS,
    MAX_SECTIONS,
    MemoryStore,
    MemoryStoreError,
)

PREFS = ["Use metric units", "Keep replies short"]
PROJECTS = ["The website lives in C:\\work\\site"]


@pytest.fixture
def store(tmp_path):
    return MemoryStore(tmp_path / "memory")


# ------------------------------------------------------------------ sections
def test_sections_are_separate_files_each_persisting_independently(tmp_path):
    store = MemoryStore.in_data_dir(tmp_path / "data")
    first = store.write("preferences", PREFS, "Preferences")
    second = store.write("projects", PROJECTS)
    assert first.title == "Preferences" and first.lines == tuple(PREFS)
    assert second.title == "projects" and second.lines == tuple(PROJECTS)
    assert sorted(p.name for p in store.root.glob("*.json")) == ["preferences.json", "projects.json"]

    # A fresh store object (another process or a restart) reads the same files.
    again = MemoryStore.in_data_dir(tmp_path / "data")
    assert [s.name for s in again.sections()] == ["preferences", "projects"]
    assert again.read("preferences") == first
    assert again.read("projects") == second


def test_writing_one_section_never_rewrites_another_section(store):
    store.write("preferences", PREFS)
    store.write("projects", PROJECTS)
    other = store.section_path("projects")
    before = other.read_bytes()
    os.utime(other, (1_000_000_000, 1_000_000_000))

    store.write("preferences", ["Use metric units", "Use 24-hour time"])
    assert other.read_bytes() == before
    assert other.stat().st_mtime == 1_000_000_000

    store.add("preferences", "No exclamation marks")
    assert other.read_bytes() == before
    assert store.read("projects").lines == tuple(PROJECTS)


def test_adding_lines_keeps_the_section_title_and_refuses_duplicates(store):
    store.write("preferences", PREFS, "My preferences")
    section = store.add("preferences", "No exclamation marks")
    assert section.title == "My preferences"
    assert section.lines == (*PREFS, "No exclamation marks")
    with pytest.raises(MemoryStoreError, match="already has that line"):
        store.add("preferences", "No exclamation marks")
    created = store.add("about", "I live in Berlin", title="About me")
    assert created.title == "About me" and created.lines == ("I live in Berlin",)


def test_deleting_or_clearing_one_section_leaves_the_others_alone(store):
    store.write("preferences", PREFS)
    store.write("projects", PROJECTS)
    store.write("about", ["I live in Berlin"])
    assert store.delete("projects") is True
    assert store.delete("projects") is False
    assert store.get("projects") is None
    assert store.sections() == [store.read("about"), store.read("preferences")]
    assert store.clear() == 2
    assert store.sections() == [] and not list(store.root.glob("*.json"))
    assert store.clear() == 0


def test_a_damaged_section_never_hides_or_blocks_the_others(store):
    store.write("preferences", PREFS)
    store.write("projects", PROJECTS)
    broken = store.section_path("projects")
    broken.write_text("{not json", encoding="utf-8")

    assert store.get("projects") is None
    with pytest.raises(MemoryStoreError, match="cannot read"):
        store.read("projects")
    assert [s.name for s in store.sections()] == ["preferences"]
    # Another section still writes normally.
    assert store.add("preferences", "Use 24-hour time").lines[-1] == "Use 24-hour time"
    # And an append never overwrites the broken file.
    with pytest.raises(MemoryStoreError, match="cannot read"):
        store.add("projects", "new line")
    assert broken.read_text(encoding="utf-8") == "{not json"


def test_a_hand_edited_section_is_trimmed_to_the_caps(store):
    store.root.mkdir(parents=True)
    lines = ["a", "a", "b\nc", "x" * (MAX_LINE_CHARS + 1), 7, *[f"line {i}" for i in range(MAX_LINES + 3)]]
    store.section_path("preferences").write_text(
        json.dumps({"version": 1, "name": "preferences", "title": "  My   notes  ", "lines": lines}),
        encoding="utf-8",
    )
    section = store.read("preferences")
    assert section.title == "My notes"
    assert section.lines == ("a", *[f"line {i}" for i in range(MAX_LINES - 1)])
    assert section.chars <= MAX_SECTION_CHARS


# ------------------------------------------------------------------ validation
@pytest.mark.parametrize(
    "name",
    ["", " ", "Preferences", "with space", "a/b", "../evil", "a.b", ".hidden", "a" * 33, "-dash", "é", None, 7],
)
def test_bad_section_names_are_refused_and_never_touch_the_disk(store, name):
    with pytest.raises(MemoryStoreError, match="section names"):
        store.write(name, ["a line"])
    assert not store.root.exists()


@pytest.mark.parametrize(
    "lines",
    [
        "one line",
        [],
        [""],
        ["   "],
        ["two\nlines"],
        ["tab\tline"],
        ["x" * (MAX_LINE_CHARS + 1)],
        ["same", "same"],
        [f"line {i}" for i in range(MAX_LINES + 1)],
        ["x" * MAX_LINE_CHARS] * (MAX_SECTION_CHARS // MAX_LINE_CHARS + 1),
        [7],
    ],
)
def test_bad_lines_are_refused(store, lines):
    with pytest.raises(MemoryStoreError):
        store.write("preferences", lines)
    assert store.sections() == []


@pytest.mark.parametrize("title", ["", "   ", "x" * 61, 7])
def test_bad_titles_are_refused(store, title):
    with pytest.raises(MemoryStoreError):
        store.write("preferences", PREFS, title)


def test_a_title_is_kept_on_one_line(store):
    assert store.write("preferences", PREFS, "  My\npreferences  ").title == "My preferences"


def test_the_number_of_sections_is_capped(store):
    for i in range(MAX_SECTIONS):
        store.write(f"section-{i}", [f"line {i}"])
    with pytest.raises(MemoryStoreError, match="at most"):
        store.write("one-too-many", ["line"])
    # Replacing an existing section still works at the cap.
    assert store.write("section-0", ["replaced"]).lines == ("replaced",)
    with pytest.raises(MemoryStoreError, match="at most"):
        store.add("one-too-many", "line")
    assert store.delete("section-0") is True
    assert store.write("one-too-many", ["line"]).name == "one-too-many"


def test_sections_with_names_that_are_not_ours_are_ignored(store):
    store.root.mkdir(parents=True)
    (store.root / "notes.txt").write_text("keep me", encoding="utf-8")
    (store.root / "Old Name.json").write_text("{}", encoding="utf-8")
    store.write("preferences", PREFS)
    assert [s.name for s in store.sections()] == ["preferences"]
    store.clear()
    assert (store.root / "notes.txt").read_text(encoding="utf-8") == "keep me"
    assert (store.root / "Old Name.json").exists()


# ------------------------------------------------------------------ concurrency and permissions
def test_parallel_writers_to_one_section_keep_every_line_and_no_temp_files(store):
    def write(i):
        MemoryStore(store.root).add("preferences", f"line {i}")

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(write, range(12)))
    assert sorted(store.read("preferences").lines) == sorted(f"line {i}" for i in range(12))
    assert not list(store.root.glob("*.tmp"))


def test_locking_one_section_never_blocks_another_section(store):
    with local_file.exclusive(
        store._lock_path("preferences"),
        MemoryStoreError,
        "locked",
        fcntl_module=local_file.fcntl,
        msvcrt_module=local_file.msvcrt,
        wait=local_file.LOCK_WAIT_S,
    ):
        store.write("about", ["I live in Berlin"])
        assert store.write("projects", PROJECTS).lines == tuple(PROJECTS)
    assert store.write("preferences", PREFS).lines == tuple(PREFS)


def test_parallel_writers_to_different_sections_each_persist(store):
    names = [f"section-{i}" for i in range(6)]

    def write(name):
        MemoryStore(store.root).write(name, [f"line for {name}"])

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(write, names))
    assert sorted(s.name for s in store.sections()) == names
    assert all(store.read(name).lines == (f"line for {name}",) for name in names)


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX permission bits")
def test_section_files_are_owner_only(store):
    store.write("preferences", PREFS)
    assert store.section_path("preferences").stat().st_mode & 0o777 == 0o600
    assert store.root.stat().st_mode & 0o777 == 0o700


# ------------------------------------------------------------------------ CLI
@pytest.fixture
def cli(tmp_path, capsys):
    cfg = tmp_path / "config.toml"
    cfg.write_text(f"data_dir = '{tmp_path / 'data'}'\n", encoding="utf-8")

    def run(*argv):
        code = main(["memory", "--config", str(cfg), *argv])
        out = capsys.readouterr()
        return code, out.out, out.err

    return run, tmp_path / "data" / "memory"


def test_cli_adds_lists_removes_and_clears_sections(cli):
    run, root = cli
    assert run("add", "preferences", "Use metric units", "--title", "Preferences")[0] == 0
    assert run("add", "preferences", "Keep replies short")[0] == 0
    assert run("add", "projects", "The site is in C:\\work")[0] == 0
    assert sorted(p.name for p in root.glob("*.json")) == ["preferences.json", "projects.json"]

    code, out, _ = run()
    assert code == 0 and "preferences (Preferences):\n  - Use metric units\n  - Keep replies short" in out
    assert "projects (projects):" in out and str(root) in out

    assert run("remove", "projects")[0] == 0
    assert "projects" not in run("list")[1]
    assert run("remove", "projects")[0] == 1
    assert run("clear")[0] == 0
    assert "no memory sections yet" in run()[1]
    assert not list(root.glob("*.json"))


def test_cli_reports_refused_memory(cli):
    run, root = cli
    code, _, err = run("add", "preferences", "x" * (MAX_LINE_CHARS + 1))
    assert code == 2 and "error:" in err
    code, _, err = run("add", "../escape", "line")
    assert code == 2 and "section names" in err
    assert not list(root.parent.rglob("escape*"))
    assert not list(root.glob("*.json"))
