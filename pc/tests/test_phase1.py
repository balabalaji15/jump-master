"""Unit tests for Phase 1 Skyfall features: local DPAPI encryption (#28),
emergency stop voice phrase (#36), and local time/region context (#33)."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "pc"))

from freefall import local_crypto  # noqa: E402
from freefall.conversation_store import ConversationStore  # noqa: E402
from freefall.memory_store import MemoryStore  # noqa: E402
from freefall_pc.features import emergency_stop, time_context  # noqa: E402


class LocalCryptoTests(unittest.TestCase):
    def test_roundtrip_and_plaintext_compat(self):
        self.assertEqual(local_crypto.open_text('{"a": 1}'), '{"a": 1}')
        if local_crypto.dpapi_available():
            sealed = local_crypto.seal_text("secret note")
            self.assertTrue(local_crypto.is_encrypted(sealed))
            self.assertNotIn("secret note", sealed)
            self.assertEqual(local_crypto.open_text(sealed), "secret note")
        else:
            self.assertEqual(local_crypto.seal_text("plain"), "plain")

    def test_memory_store_uses_encryption(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = MemoryStore(tmp)
            store.write("prefs", ["prefers dark mode"], "Preferences")
            raw = store.section_path("prefs").read_text(encoding="utf-8")
            if local_crypto.dpapi_available():
                self.assertTrue(local_crypto.is_encrypted(raw))
                self.assertNotIn("prefers dark mode", raw)
            loaded = store.read("prefs")
            self.assertEqual(loaded.lines, ("prefers dark mode",))

    def test_conversation_store_uses_encryption(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ConversationStore(tmp)
            entry = store.append("user", "open notepad", "task", now=1700000000.0)
            files = list(Path(tmp).glob("*.jsonl"))
            self.assertEqual(len(files), 1)
            raw = files[0].read_text(encoding="utf-8").strip()
            if local_crypto.dpapi_available():
                self.assertTrue(local_crypto.is_encrypted(raw))
                self.assertNotIn("open notepad", raw)
            recent = store.recent(5)
            self.assertEqual(len(recent), 1)
            self.assertEqual(recent[0].text, entry.text)

    def test_disable_dpapi_env_keeps_plaintext(self):
        with mock.patch.dict(os.environ, {"SKYFALL_DISABLE_DPAPI": "1"}):
            self.assertFalse(local_crypto.dpapi_available())
            self.assertEqual(local_crypto.seal_text("hello"), "hello")


class EmergencyStopTests(unittest.TestCase):
    def test_phrase_matching(self):
        self.assertTrue(emergency_stop.matches_emergency_stop("red alert", "red alert"))
        self.assertTrue(emergency_stop.matches_emergency_stop("Please, Red Alert!", "red alert"))
        self.assertFalse(emergency_stop.matches_emergency_stop("reddit alert", "red alert"))
        self.assertFalse(emergency_stop.matches_emergency_stop("hello world", ""))

    def test_validation(self):
        emergency_stop.check("red alert", {})
        with self.assertRaises(ValueError):
            emergency_stop.check("x", {})
        with self.assertRaises(ValueError):
            emergency_stop.check("a" * 61, {})


class TimeContextTests(unittest.TestCase):
    def test_supplied_context_lines(self):
        lines = time_context.current_lines(
            {
                "local_time": "2026-12-30 20:15",
                "timezone": "India Standard Time",
                "utc_offset": "+05:30",
                "region": "en-IN",
            }
        )
        self.assertEqual(len(lines), 2)
        self.assertIn("2026-12-30 20:15", lines[1])
        self.assertIn("India Standard Time", lines[1])
        self.assertIn("en-IN", lines[1])

    def test_host_fallback_lines(self):
        lines = time_context.current_lines(None)
        self.assertEqual(len(lines), 2)
        self.assertIn("Local time:", lines[1])


if __name__ == "__main__":
    unittest.main()
