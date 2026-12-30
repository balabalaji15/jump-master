"""Secure software management helper (req #18).

Computes SHA-256 checksums and verifies downloaded installers/executables
against an expected hash before installation. Used via ``settings_query``
(``verify_download``) or directly in Python tests. Never executes the file.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from freefall_pc import hooks

BLOCKED_SUFFIXES = (".bat", ".cmd", ".ps1", ".vbs", ".js", ".scr", ".hta")
CHUNK_BYTES = 1 << 20


def sha256_file(path: str | Path) -> str:
    target = Path(path)
    if not target.is_file():
        raise ValueError("File not found for integrity check.")
    digest = hashlib.sha256()
    with target.open("rb") as fh:
        while True:
            chunk = fh.read(CHUNK_BYTES)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def verify_download(path: str | Path, expected_sha256: str = "") -> dict:
    target = Path(path)
    actual = sha256_file(target)
    suffix = target.suffix.lower()
    expected = (expected_sha256 or "").strip().lower()
    if expected and expected != actual:
        return {"ok": False, "sha256": actual, "reason": "Checksum does not match the expected value."}
    if suffix in BLOCKED_SUFFIXES:
        return {"ok": False, "sha256": actual, "reason": "Script files require manual review before running."}
    return {"ok": True, "sha256": actual, "matched_expected": bool(expected)}


@hooks.settings_query("verify_download")
def query_verify(args):
    if not args:
        raise ValueError("Provide a file path to check.")
    expected = args[1] if len(args) > 1 else ""
    return verify_download(args[0], expected)
