"""Unit tests for Phase 2-4 Skyfall features."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "pc"))

from freefall_pc.features import (  # noqa: E402
    activity_log,
    correction_memory,
    download_guard,
    resource_guard,
    session_persistence,
    tone_adapter,
    user_profile,
    voice_aliases,
)


class Phase2to4Tests(unittest.TestCase):
    def test_correction_memory_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = SimpleNamespace(data_dir=tmp)
            self.assertTrue(correction_memory.remember_correction(cfg, "Save CSV files to Reports instead of Desktop"))
            self.assertFalse(correction_memory.remember_correction(cfg, "Save CSV files to Reports instead of Desktop"))
            sec = correction_memory.open_store(cfg).get(correction_memory.SECTION)
            self.assertIsNotNone(sec)
            self.assertIn("Save CSV files to Reports instead of Desktop", sec.lines)

    def test_activity_log_encrypted_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = SimpleNamespace(data_dir=tmp)
            activity_log.append_activity(cfg, "done", "Sorted Downloads", app="Explorer", mode="Drive", now=1700000000.0)
            items = activity_log.recent_activity(cfg, limit=5)
            self.assertEqual(len(items), 1)
            self.assertEqual(items[0]["summary"], "Sorted Downloads")
            self.assertEqual(items[0]["app"], "Explorer")

    def test_voice_aliases_validation_and_lines(self):
        aliases = {"clean desk": "sort my downloads folder"}
        voice_aliases.check(aliases, {})
        lines = voice_aliases.alias_lines(aliases)
        self.assertEqual(len(lines), 2)
        self.assertIn("clean desk", lines[1])

    def test_user_profile_validation_and_lines(self):
        prof = {"name": "Balaji", "role": "Developer", "preferences": "Short replies"}
        user_profile.check(prof, {})
        lines = user_profile.profile_lines(prof)
        self.assertEqual(len(lines), 2)
        self.assertIn("Balaji", lines[1])

    def test_tone_detection(self):
        self.assertEqual(tone_adapter.detect_tone("Please fix this broken button"), "frustrated")
        self.assertEqual(tone_adapter.detect_tone("Do this asap"), "urgent")
        self.assertEqual(tone_adapter.detect_tone("That is awesome"), "upbeat")
        self.assertEqual(tone_adapter.detect_tone("How does this work"), "curious")
        self.assertEqual(tone_adapter.detect_tone("Open Notepad"), "calm")

    def test_session_close_phrase(self):
        self.assertTrue(session_persistence.is_close_command("Please close session now"))
        self.assertFalse(session_persistence.is_close_command("Open browser"))

    def test_download_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "app.msi"
            p.write_bytes(b"hello skyfall")
            digest = download_guard.sha256_file(p)
            self.assertTrue(download_guard.verify_download(p, digest)["ok"])
            self.assertFalse(download_guard.verify_download(p, "0" * 64)["ok"])
            bad = Path(tmp) / "run.ps1"
            bad.write_text("Write-Host hi", encoding="utf-8")
            self.assertFalse(download_guard.verify_download(bad)["ok"])

    def test_resource_guard(self):
        info = resource_guard.system_summary()
        self.assertGreaterEqual(info["cpu_count"], 1)
        self.assertGreaterEqual(info["recommended_parallel_desks"], 1)


if __name__ == "__main__":
    unittest.main()
