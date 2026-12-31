"""Skyfall update checks: voice profile & Smart Noise Cancellation, verification and
status protocol wording, and resource monitoring/self-healing."""

import importlib
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from freefall_pc import hooks
from freefall_pc.context import TaskContext
from freefall_pc.features import resource_guard, status_protocol, visual_verify

PC = Path(__file__).resolve().parents[1]


def ctx(vendor="openai"):
    req = dict(vendor=vendor, model="gpt-4.1-mini", key="sk-test", task="Open Notepad",
               context="", instructions="", desktop=True, mode="guide", app="FixtureApp",
               identity="4312-133700000000000000", approved=True)
    return TaskContext(req, SimpleNamespace(data_dir=""))


def test_status_protocol_uses_exact_confirmation_words():
    assert status_protocol.DONE == "Done"
    assert status_protocol.COMMAND_EXECUTED == "Command executed"
    assert status_protocol.ACCESS_GRANTED == "Access granted"
    assert status_protocol.confirmation("completed") == "Done"
    assert status_protocol.confirmation("executed") == "Command executed"
    assert status_protocol.confirmation("Access granted") == "Access granted"
    assert status_protocol.confirmation("something else") == ""
    assert status_protocol.natural_status("executed") == "The command ran successfully."
    assert status_protocol.natural_status("failed") == "That did not work. Check the details and try again."
    assert "error" not in status_protocol.natural_status("unknown").lower()


def test_visual_verify_guidance_covers_pre_post_checks_and_protocol():
    lines = visual_verify.memory(ctx())
    text = "\n".join(lines)
    assert "Validate commands, text and actions first" in text
    assert "sequential steps in order" in text
    assert "target window, focused field and cursor" in text
    assert "inspect the screen, self-correct" in text
    assert "Done, Command executed, Access granted" in text
    assert "never echo" in text and "full context" in text and "statuses plainly" in text
    assert any("window" in x.lower() for x in visual_verify.PRE_ACTION_CHECKS)
    assert any("self-correct" in x.lower() for x in visual_verify.POST_ACTION_CHECKS)
    assert visual_verify.memory(ctx("controls")) == []
    assert visual_verify.memory(ctx("fake")) == []


def test_visual_verify_registers_only_memory_guidance():
    fresh = hooks.Registry()
    old = hooks.use(fresh)
    old_hook = visual_verify.memory
    try:
        importlib.reload(visual_verify)
        assert len(fresh.memory) == 1
        assert fresh.fields == {} and fresh.config == [] and fresh.ops == {}
        assert fresh.client_messages == [] and fresh.brain_messages == []
    finally:
        hooks.use(old)
        visual_verify.memory = old_hook


def test_resource_guard_detects_anomalies_and_chooses_recovery():
    verdict = resource_guard.evaluate({
        "memory_percent": 95, "disk_free_percent": 3, "process_mb": 900, "api_errors": 7,
    })
    assert verdict["level"] == "critical"
    assert "trim-working-set" in verdict["actions"] and "clear-cache" in verdict["actions"]
    assert "free-disk-space" in verdict["actions"] and "pause-requests" in verdict["actions"]
    assert any("Memory" in m for m in verdict["messages"])
    healthy = resource_guard.evaluate({"memory_percent": 40, "disk_free_percent": 60, "process_mb": 100, "api_errors": 0})
    assert healthy["level"] == "ok" and healthy["actions"] == []


def test_api_error_classification_is_plain_and_actionable():
    assert resource_guard.classify_api_failure("HTTP 401 Unauthorized invalid key")["action"] == "check_key"
    assert resource_guard.classify_api_failure("HTTP 429 rate limit")["action"] == "wait"
    assert resource_guard.classify_api_failure("ReadTimeout connection reset")["retryable"] is True
    assert resource_guard.classify_api_failure("HTTP 404 model_not_found")["action"] == "check_model"


def test_self_heal_and_disk_cleanup_never_touch_user_files(tmp_path, monkeypatch):
    monkeypatch.setattr(resource_guard, "trim_working_set", lambda: True)
    monkeypatch.setattr(resource_guard, "clear_caches", lambda: 3)
    old = time.time() - 7200
    stale = tmp_path / "skyfall-old.tmp"
    stale.write_text("x", encoding="utf-8")
    import os
    os.utime(stale, (old, old))
    fresh = tmp_path / "skyfall-new.tmp"
    fresh.write_text("x", encoding="utf-8")
    mine = tmp_path / "notes.txt"
    mine.write_text("keep", encoding="utf-8")
    os.utime(mine, (old, old))
    monkeypatch.setattr(resource_guard.tempfile, "gettempdir", lambda: str(tmp_path))
    result = resource_guard.self_heal(["trim-working-set", "clear-cache", "free-disk-space"])
    assert "cleared caches" in result["actions"]
    assert "released unused memory" in result["actions"]
    assert any("stale temporary" in a for a in result["actions"])
    assert not stale.exists() and fresh.exists() and mine.exists()


def test_health_report_shape_and_checks():
    report = resource_guard.health_report()
    assert report["ok"] is True and report["level"] in ("ok", "warning", "critical")
    assert isinstance(report["status"], str) and report["status"]
    names = [c["name"] for c in report["checks"]]
    assert names == ["Local memory", "Data folder", "Secret redaction", "Obscura browser", "Offline speech"]
    assert all(set(c) >= {"name", "ok", "detail"} for c in report["checks"])
    assert set(report["snapshot"]) >= {"cpu_count", "memory_percent", "disk_free_percent", "process_mb"}


def test_api_error_events_are_counted_without_being_changed(monkeypatch):
    monkeypatch.setattr(resource_guard, "_api_errors", {"count": 0, "last": "", "last_at": 0.0})
    event = {"type": "error", "data": {"message": "Model call failed (openai): HTTP 429 rate limit"}}
    assert resource_guard.observe_api_error(ctx(), event) is None
    assert resource_guard._api_errors["count"] == 1
    assert "429" in resource_guard._api_errors["last"]
    resource_guard.observe_api_error(ctx(), {"type": "error", "data": {"message": "A step was declined"}})
    assert resource_guard._api_errors["count"] == 1
    assert resource_guard.recent_api_errors() == 1
    resource_guard._api_errors["last_at"] = time.time() - 900
    assert resource_guard.recent_api_errors() == 0


def test_voice_profile_and_smart_noise_sources():
    native = (PC / "Native.cs").read_text(encoding="utf-8")
    voice = (PC / "features" / "VoiceProfile.cs").read_text(encoding="utf-8")
    sound = (PC / "features" / "SoundRules.cs").read_text(encoding="utf-8")
    live = (PC / "features" / "Live.cs").read_text(encoding="utf-8")
    offline = (PC / "features" / "OfflineSpeech.cs").read_text(encoding="utf-8")
    stream = (PC / "features" / "NoiseAudioStream.cs").read_text(encoding="utf-8")
    assert "SpeakWithVoiceProfile(speaker,text)" in native
    assert "FilteredWaveInStream" in native and "speech.SetInputToAudioStream" in native
    assert 'AddSettingsSection("Voice profile"' in voice
    assert "VoiceName" in voice and "VoicePitch" in voice and "VoiceSpeed" in voice and "SmartNoise" in voice
    assert "SelectVoice(pick)" in voice and "lockedVoiceName" in voice
    assert "BuildSsml" in sound and "SapiRate" in sound and "class NoiseCancellation" in sound
    assert "cfg.SmartNoise" in live and "liveNoise.Process(pcm)" in live
    assert "WaveRecorder.Start(SpeechRate,cfg.SmartNoise)" in offline and "filter.Process(chunk)" in offline
    assert "waveInOpen" in stream and "filter.Process(pcm)" in stream


def test_resource_and_status_features_are_wired_in_the_app():
    status = (PC / "features" / "StatusProtocol.cs").read_text(encoding="utf-8")
    guard = (PC / "features" / "ResourceGuard.cs").read_text(encoding="utf-8")
    settings = (PC / "features" / "SettingsMore.cs").read_text(encoding="utf-8")
    assert "Command executed" in status and "Access granted" in status and "Check_StatusProtocol" in status
    assert 'AddSettingsSection("System health"' in guard and "RunSystemHealth" in guard
    assert 'AddSetupCheck("System health"' in guard
    assert "want 6 of 35" in settings
    assert "titled.Count!=35" in settings
