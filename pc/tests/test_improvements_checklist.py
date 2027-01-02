"""Unit tests covering the newly added Skyfall improvement modules."""

from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "pc"))

from freefall_pc.features import (  # noqa: E402
    arise,
    dynamic_widgets,
    event_calendar,
    mouse_gestures,
    notifications,
    pipeline_planner,
    security_scan,
    semantic_verify,
    self_heal,
    upgrade_mode,
)


class ImprovementsChecklistTests(unittest.TestCase):
    def test_arise_capture_and_recall(self):
        self.assertTrue(arise.is_arise_command("Skyfall arise"))
        self.assertTrue(arise.is_arise_command("Arise"))
        self.assertFalse(arise.is_arise_command("Open notepad"))
        raw_elements = [
            {"role": "button", "name": "Deploy"},
            {"role": "text", "name": "Status", "value": "Build succeeded"},
        ]
        formatted = arise.format_elements(raw_elements)
        self.assertIn("Deploy", formatted)
        self.assertIn("Build succeeded", formatted)
        with tempfile.TemporaryDirectory() as tmp:
            cfg = SimpleNamespace(data_dir=tmp)
            arise.save_snapshot(cfg, "VS Code", formatted, title="Skyfall", now=1700000000.0)
            items = arise.recall_snapshots(cfg, query="Deploy", limit=5)
            self.assertEqual(len(items), 1)
            self.assertEqual(items[0]["app"], "VS Code")
            ctx = SimpleNamespace(request={"vendor": "gemini"}, config=cfg, state={})
            mem = arise.memory(ctx)
            self.assertTrue(mem and any("Build succeeded" in line for line in mem))

    def test_upgrade_command_detection(self):
        self.assertTrue(upgrade_mode.is_upgrade_command("Upgrade VS Code"))
        self.assertEqual(upgrade_mode.extract_target("Upgrade to Antigravity"), "Antigravity")
        self.assertEqual(upgrade_mode.extract_target("Upgrade to VS Code"), "VS Code")
        self.assertFalse(upgrade_mode.is_upgrade_command("exit upgrade"))
        self.assertTrue(upgrade_mode.is_exit_upgrade("Please exit upgrade now"))

    def test_mouse_gestures(self):
        self.assertEqual(mouse_gestures.recognize_gesture([(0, 0), (100, 0)]), "right")
        self.assertEqual(mouse_gestures.recognize_gesture([(0, 0), (0, 100), (100, 100)]), "L")
        self.assertIsNone(mouse_gestures.recognize_gesture([(0, 0), (4, 4)]))

    def test_dynamic_widgets(self):
        w = dynamic_widgets.build_widget("metric", "CPU Usage", {"value": 34})
        self.assertEqual(w["kind"], "metric")
        with self.assertRaises(ValueError):
            dynamic_widgets.build_widget("invalid", "Bad")

    def test_notifications_focus_filter(self):
        items = [
            {"id": 1, "priority": "low"},
            {"id": 2, "priority": "normal"},
            {"id": 3, "priority": "high"},
            {"id": 4, "priority": "critical"},
        ]
        self.assertEqual([x["id"] for x in notifications.filter_notifications(items, "deep_work")], [4, 3])
        self.assertEqual([x["id"] for x in notifications.filter_notifications(items, "meeting")], [4])

    def test_event_calendar(self):
        self.assertEqual(event_calendar.observance_for(date(2027, 1, 1)), "New Year's Day")
        self.assertIsNone(event_calendar.observance_for(date(2027, 3, 14)))

    def test_security_scan(self):
        result = security_scan.scan_posture()
        self.assertIn("dpapi_encryption", result)
        self.assertTrue(result["exfiltration_guard"])

    def test_pipeline_planner(self):
        steps = pipeline_planner.decompose_pipeline("Open browser, then search weather and then take note")
        self.assertEqual(len(steps), 3)
        self.assertEqual(steps[0]["step"], 1)
        caps = pipeline_planner.negotiate_capabilities()
        self.assertTrue(caps["mcp"])

    def test_semantic_verify(self):
        self.assertEqual(semantic_verify.verify_outcome(["saved", "done"], "File saved, all done")["status"], "verified")
        self.assertEqual(semantic_verify.verify_outcome(["saved", "error"], "File saved")["status"], "partial")
        self.assertEqual(semantic_verify.verify_outcome(["saved"], "Nothing happened")["status"], "unverified")

    def test_self_heal_and_predictive_resources(self):
        self.assertIn("refresh_elements", self_heal.recover_plan("stale_target"))
        self.assertEqual(self_heal.predict_resources("research")["parallel_desks"], 4)
        self.assertEqual(self_heal.predict_resources("unknown")["workload"], "idle")


if __name__ == "__main__":
    unittest.main()
