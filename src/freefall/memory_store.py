"""Agent memory stored locally in sections, one file per section.

Each section is a short list of plain-text lines saved in its own JSON file
under the data directory (``data_dir/memory/<name>.json``, by default
``~/.freefall/memory/<name>.json``). Sections are
independent: writing, appending to, locking or deleting one section never
reads or rewrites another section's file, so one damaged or removed section
does not take the others with it.

Storage is local disk only: no network, no database, no telemetry. File names
come only from validated section names. Every write takes that section's own
lock and replaces its file atomically (a temp file in the same folder, then
os.replace), so a reader sees the old file or the new one, never half.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

from . import local_crypto, local_file

SECTION_VERSION = 1
SECTION_DIR = "memory"
NAME_RE = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}")

MAX_SECTIONS = 12
MAX_TITLE = 60
MAX_LINES = 20
MAX_LINE_CHARS = 300
MAX_SECTION_CHARS = 2000
MAX_TOTAL_CHARS = 6000


class MemoryStoreError(ValueError):
    """A section name, title or line the store refuses, or a file it cannot read."""


def check_name(name: object) -> str:
    """A section name is also its file name stem: 1-32 of a-z, 0-9, _ and -."""
    if not isinstance(name, str) or not NAME_RE.fullmatch(name):
        raise MemoryStoreError("memory section names use 1 to 32 lowercase letters, digits, - or _")
    return name


def check_title(title: object, name: str) -> str:
    """The name shown for a section; defaults to the section name."""
    if title is None:
        return name
    if not isinstance(title, str):
        raise MemoryStoreError("a memory section title is one line of plain text")
    title = " ".join(title.split())
    if not title or len(title) > MAX_TITLE or not title.isprintable():
        raise MemoryStoreError(f"a memory section title is printable and at most {MAX_TITLE} characters")
    return title


def check_line(line: object) -> str:
    """One memory line: one line of printable plain text, stripped."""
    if not isinstance(line, str):
        raise MemoryStoreError("a memory line is one line of plain text")
    line = line.strip()
    if not line:
        raise MemoryStoreError("a memory line cannot be empty")
    if not line.isprintable():
        raise MemoryStoreError("a memory line is one line of plain text")
    if len(line) > MAX_LINE_CHARS:
        raise MemoryStoreError(f"a memory line is at most {MAX_LINE_CHARS} characters")
    return line


def check_lines(lines: object) -> tuple[str, ...]:
    """A section's lines: at least one, no exact duplicates, within the caps."""
    if not isinstance(lines, (list, tuple)):
        raise MemoryStoreError("a memory section is a list of lines")
    out: list[str] = []
    for raw in lines:
        line = check_line(raw)
        if line in out:
            raise MemoryStoreError("a memory section cannot repeat the same line")
        out.append(line)
    if not out:
        raise MemoryStoreError("a memory section needs at least one line")
    if len(out) > MAX_LINES:
        raise MemoryStoreError(f"a memory section has at most {MAX_LINES} lines")
    if sum(len(x) for x in out) > MAX_SECTION_CHARS:
        raise MemoryStoreError(f"a memory section has at most {MAX_SECTION_CHARS} characters in all")
    return tuple(out)


@dataclass(frozen=True)
class MemorySection:
    """One saved memory section: its name, the title shown, and its lines."""

    name: str
    title: str
    lines: tuple[str, ...]

    @property
    def chars(self) -> int:
        return sum(len(line) for line in self.lines)


class MemoryStore:
    """Sectioned agent memory in one folder on the local disk.

    Each section is ``<root>/<name>.json`` with its own ``<name>.lock``. The
    section files never reference each other. A broken or missing section is
    skipped when listing (``sections``/``get``) so it cannot hide the others.
    """

    def __init__(self, root: str | Path):
        self.root = Path(root).expanduser()

    @classmethod
    def in_data_dir(cls, data_dir: str | Path) -> MemoryStore:
        return cls(Path(data_dir).expanduser() / SECTION_DIR)

    # ----------------------------------------------------------------- paths
    def section_path(self, name: str) -> Path:
        return self.root / (check_name(name) + ".json")

    def _lock_path(self, name: str) -> Path:
        return self.root / (name + ".lock")

    def _section_names(self) -> list[str]:
        if not self.root.is_dir():
            return []
        return sorted(p.stem for p in self.root.glob("*.json") if NAME_RE.fullmatch(p.stem))

    # ------------------------------------------------------------------ read
    def _parse_section(self, path: Path) -> MemorySection:
        """Read one section file; raises MemoryStoreError when it is unusable."""
        name = path.stem
        try:
            text = local_crypto.open_text(path.read_text(encoding="utf-8"))
            raw = json.loads(text)
        except (OSError, ValueError) as exc:
            raise MemoryStoreError(f"cannot read memory section {path.name}: {exc}") from exc
        if not isinstance(raw, dict):
            raise MemoryStoreError(f"cannot read memory section {path.name}: not a section")
        version = raw.get("version", SECTION_VERSION)
        if type(version) is not int or version != SECTION_VERSION:
            raise MemoryStoreError(f"cannot read memory section {path.name}: unsupported version")
        if raw.get("name", name) != name:
            raise MemoryStoreError(f"cannot read memory section {path.name}: wrong section name")
        try:
            title = check_title(raw.get("title", name), name)
        except MemoryStoreError:
            title = name
        raw_lines = raw.get("lines")
        if not isinstance(raw_lines, list):
            raise MemoryStoreError(f"cannot read memory section {path.name}: no lines list")
        # The file can be edited by hand: keep only what the caps allow.
        lines: list[str] = []
        chars = 0
        for item in raw_lines:
            try:
                line = check_line(item)
            except MemoryStoreError:
                continue
            if line in lines or len(lines) >= MAX_LINES:
                continue
            if chars + len(line) > MAX_SECTION_CHARS:
                break
            lines.append(line)
            chars += len(line)
        if not lines:
            raise MemoryStoreError(f"cannot read memory section {path.name}: no usable lines")
        return MemorySection(name, title, tuple(lines))

    def read(self, name: str) -> MemorySection:
        """The named section; raises MemoryStoreError when missing or unreadable."""
        path = self.section_path(name)
        if not path.is_file():
            raise MemoryStoreError(f"no memory section named {name}")
        return self._parse_section(path)

    def get(self, name: str) -> MemorySection | None:
        """The named section, or None when it is missing or unreadable. Never raises
        for a missing or broken file: one bad section never hides the others."""
        try:
            path = self.section_path(name)
        except MemoryStoreError:
            return None
        if not path.is_file():
            return None
        try:
            return self._parse_section(path)
        except MemoryStoreError:
            return None

    def sections(self) -> list[MemorySection]:
        """Every readable section, by name. Unreadable files are skipped."""
        if not self.root.is_dir():
            return []
        out = []
        for path in sorted(self.root.glob("*.json")):
            if not NAME_RE.fullmatch(path.stem):
                continue
            try:
                out.append(self._parse_section(path))
            except MemoryStoreError:
                continue
        return out

    # ----------------------------------------------------------------- write
    def _locked(self, name: str):
        """One writer at a time for this section only. The lock is a lock file
        named after the section, so writers to other sections never wait on it."""
        return local_file.exclusive(
            self._lock_path(name),
            MemoryStoreError,
            "another program kept the memory section locked; try again",
            fcntl_module=local_file.fcntl,
            msvcrt_module=local_file.msvcrt,
            wait=local_file.LOCK_WAIT_S,
        )

    def _write_section(self, name: str, section: MemorySection) -> None:
        """Replace this section's file atomically. Call with its lock held."""
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.root, prefix=name + ".", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:  # mkstemp makes it 0600
                payload = json.dumps(
                    {
                        "version": SECTION_VERSION,
                        "name": section.name,
                        "title": section.title,
                        "lines": list(section.lines),
                    },
                    ensure_ascii=False,
                    indent=2,
                )
                fh.write(local_crypto.seal_text(payload))
            local_file.while_shared(lambda: os.replace(tmp, self.section_path(name)))
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise

    def write(self, name: str, lines: list[str], title: str | None = None) -> MemorySection:
        """Save one section, replacing only its own file. Other sections are never
        opened or rewritten. Raises MemoryStoreError on invalid input or when the
        store already holds MAX_SECTIONS other sections."""
        name = check_name(name)
        section = MemorySection(name, check_title(title, name), check_lines(lines))
        with self._locked(name):
            path = self.section_path(name)
            if not path.exists() and len(self._section_names()) >= MAX_SECTIONS:
                raise MemoryStoreError(f"memory is kept in at most {MAX_SECTIONS} sections; remove one first")
            self._write_section(name, section)
        return section

    def add(self, name: str, line: str, title: str | None = None) -> MemorySection:
        """Add one line to a section, creating the section if it does not exist.
        An existing broken section is never overwritten."""
        name = check_name(name)
        line = check_line(line)
        with self._locked(name):
            path = self.section_path(name)
            if path.exists():
                current = self._parse_section(path)
                if line in current.lines:
                    raise MemoryStoreError(f"{name} already has that line")
                section = MemorySection(name, current.title, check_lines([*current.lines, line]))
            else:
                if len(self._section_names()) >= MAX_SECTIONS:
                    raise MemoryStoreError(f"memory is kept in at most {MAX_SECTIONS} sections; remove one first")
                section = MemorySection(name, check_title(title, name), (line,))
            self._write_section(name, section)
        return section

    def delete(self, name: str) -> bool:
        """Forget one section (its file only); returns whether it existed."""
        name = check_name(name)
        if not self.root.is_dir():
            return False
        with self._locked(name):
            path = self.section_path(name)
            existed = path.exists()
            if existed:
                local_file.while_shared(lambda: path.unlink(missing_ok=True))
        return existed

    def clear(self) -> int:
        """Forget every section; returns how many section files were removed."""
        if not self.root.is_dir():
            return 0
        removed = 0
        for name in self._section_names():
            path = self.root / (name + ".json")
            local_file.while_shared(lambda p=path: p.unlink(missing_ok=True))
            removed += 1
        for lock in self.root.glob("*.lock"):
            try:
                lock.unlink()
            except OSError:
                pass
        return removed
