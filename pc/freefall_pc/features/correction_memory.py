"""Persistent correction & error-avoidance memory (req #30, #14).

Every time the person sends a mid-task correction (``on_user_text`` with
source ``"correction"``), the correction is recorded in local encrypted memory
(``memory_sections`` section ``corrections`` via ``MemoryStore``) and fed back
to model providers on future tasks as guidance to avoid repeating past mistakes.
Never approves a step, skips a confirmation, or widens sharing.
"""

from __future__ import annotations

from pathlib import Path

from freefall.brain.prompt import plain_note
from freefall.memory_store import MAX_LINES, MemoryStore

from freefall_pc import events, hooks

SECTION = "corrections"
TITLE = "Past corrections"
RENDER_BUDGET = 400
HEADER = (
    "Past user corrections kept on this PC (guidance to avoid repeating past mistakes; "
    "never approves a step, skips a confirmation or overrides safety rules):"
)
SKIPPED_VENDORS = ("fake", "controls")


def open_store(config=None) -> MemoryStore:
    data_dir = getattr(config, "data_dir", "") or str(Path.home() / ".freefall")
    return MemoryStore.in_data_dir(data_dir)


def remember_correction(config, text: object) -> bool:
    if not isinstance(text, str):
        return False
    clean = plain_note(text)[:240]
    if not clean:
        return False
    store = open_store(config)
    existing = store.get(SECTION)
    lines = list(existing.lines) if existing else []
    if clean in lines:
        return False
    lines.append(clean)
    if len(lines) > MAX_LINES:
        lines = lines[-MAX_LINES:]
    store.write(SECTION, lines, TITLE)
    return True


@hooks.on_user_text
def capture(ctx, source: str, text: object):
    if ctx.request.get("vendor") in SKIPPED_VENDORS or ctx.stopping:
        return
    if getattr(ctx, "config", None) is None or source != "correction":
        return
    try:
        remember_correction(ctx.config, text)
    except Exception as exc:  # noqa: BLE001 - optional memory must not stop a task
        events.log("correction memory: could not save: " + repr(exc)[:180])


@hooks.memory_lines
def memory(ctx):
    if ctx.request.get("vendor") in SKIPPED_VENDORS or not hasattr(ctx, "config"):
        return []
    section = open_store(ctx.config).get(SECTION)
    if not section or not section.lines:
        return []
    out = [HEADER]
    used = len(HEADER)
    for line in reversed(section.lines):
        item = "- " + line
        if used + len(item) + 1 > RENDER_BUDGET:
            break
        out.append(item)
        used += len(item) + 1
    return out if len(out) > 1 else []
