"""Resource management, self-healing and automated health checks (req #20, #23).

Monitors memory, disk and process use with no third-party dependencies. During
a task it samples periodically, trims unused working set and clears Python
caches when a threshold is crossed, and reports the result in plain language.
The Settings page also runs the same self-heal and the integration health
checks (local memory, encryption, data folder, Obscura browser, offline
speech) on a timer or on demand through ``bridge.py --query system-health``.
"""

from __future__ import annotations

import asyncio
import ctypes
import gc
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

from freefall_pc import events, hooks
from freefall_pc.context import TaskContext  # noqa: F401 - kept for feature imports

DEFAULT_THRESHOLDS = {
    "memory_warning": 78.0,
    "memory_critical": 90.0,
    "disk_free_warning": 12.0,
    "disk_free_critical": 5.0,
    "process_mb_critical": 800.0,
    "api_errors_critical": 6,
}
MONITOR_SECONDS = 25.0
_last_heal = {"at": 0.0, "actions": [], "collected": 0}
_api_errors = {"count": 0, "last": "", "last_at": 0.0}


def _win_memory() -> dict:
    if sys.platform != "win32":
        return {}
    try:
        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]
        status = MEMORYSTATUSEX()
        status.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return {}
        total = int(status.ullTotalPhys)
        avail = int(status.ullAvailPhys)
        return {
            "memory_total_mb": round(total / 1048576, 1),
            "memory_available_mb": round(avail / 1048576, 1),
            "memory_percent": round(float(status.dwMemoryLoad), 1),
        }
    except Exception:
        return {}


def _posix_memory() -> dict:
    try:
        values = {}
        for line in Path("/proc/meminfo").read_text().splitlines():
            key, _, rest = line.partition(":")
            values[key] = int(rest.strip().split()[0])
        total = values.get("MemTotal", 0)
        avail = values.get("MemAvailable", values.get("MemFree", 0))
        if total:
            return {
                "memory_total_mb": round(total / 1024, 1),
                "memory_available_mb": round(avail / 1024, 1),
                "memory_percent": round((total - avail) * 100.0 / total, 1),
            }
    except Exception:
        pass
    return {}


def process_memory_mb() -> float:
    if sys.platform == "win32":
        try:
            class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
                _fields_ = [
                    ("cb", ctypes.c_ulong),
                    ("PageFaultCount", ctypes.c_ulong),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                ]
            counters = PROCESS_MEMORY_COUNTERS()
            counters.cb = ctypes.sizeof(counters)
            handle = ctypes.windll.kernel32.GetCurrentProcess()
            if ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
                return round(counters.WorkingSetSize / 1048576, 1)
        except Exception:
            pass
    try:
        import resource
        usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return round(usage / (1048576 if sys.platform == "darwin" else 1024), 1)
    except Exception:
        return 0.0


def system_summary(data_dir: str | Path | None = None) -> dict:
    cpus = os.cpu_count() or 1
    mem = _win_memory() if sys.platform == "win32" else _posix_memory()
    disk = {}
    try:
        target = Path(data_dir) if data_dir else Path.home()
        usage = shutil.disk_usage(target if target.exists() else target.parent)
        disk = {
            "disk_free_gb": round(usage.free / (1 << 30), 1),
            "disk_free_percent": round(usage.free * 100.0 / usage.total, 1) if usage.total else 0.0,
        }
    except Exception:
        pass
    out = {
        "cpu_count": cpus,
        "recommended_parallel_desks": max(1, min(5, cpus // 2)),
        "process_mb": process_memory_mb(),
    }
    out.update(mem)
    out.update(disk)
    return out


def evaluate(snapshot: dict, thresholds: dict | None = None) -> dict:
    """Pure policy over one snapshot: anomalies and recovery actions."""
    limits = dict(DEFAULT_THRESHOLDS)
    if thresholds:
        limits.update(thresholds)
    anomalies = []
    actions = []
    memory = snapshot.get("memory_percent")
    if isinstance(memory, (int, float)):
        if memory >= limits["memory_critical"]:
            anomalies.append({"metric": "memory", "level": "critical",
                              "message": f"Memory use is very high ({memory:.0f}%)."})
            actions.extend(["trim-working-set", "clear-cache"])
        elif memory >= limits["memory_warning"]:
            anomalies.append({"metric": "memory", "level": "warning",
                              "message": f"Memory use is high ({memory:.0f}%)."})
            actions.extend(["trim-working-set", "clear-cache"])
    disk_free = snapshot.get("disk_free_percent")
    if isinstance(disk_free, (int, float)):
        if disk_free <= limits["disk_free_critical"]:
            anomalies.append({"metric": "disk", "level": "critical",
                              "message": f"Free disk space is very low ({disk_free:.0f}%)."})
            actions.append("free-disk-space")
        elif disk_free <= limits["disk_free_warning"]:
            anomalies.append({"metric": "disk", "level": "warning",
                              "message": f"Free disk space is low ({disk_free:.0f}%)."})
            actions.append("free-disk-space")
    process = snapshot.get("process_mb")
    if isinstance(process, (int, float)) and process >= limits["process_mb_critical"]:
        anomalies.append({"metric": "process", "level": "critical",
                          "message": f"Skyfall is using {process:.0f} MB of memory."})
        actions.extend(["trim-working-set", "clear-cache"])
    if isinstance(snapshot.get("api_errors"), int) and snapshot["api_errors"] >= limits["api_errors_critical"]:
        anomalies.append({"metric": "api", "level": "warning",
                          "message": "Several model requests failed in a row."})
        actions.append("pause-requests")
    for item in snapshot.get("anomalies") or []:
        if isinstance(item, dict):
            anomalies.append(item)
    level = "critical" if any(a.get("level") == "critical" for a in anomalies) else (
        "warning" if anomalies else "ok")
    return {
        "level": level,
        "anomalies": anomalies,
        "messages": [a.get("message", "") for a in anomalies if a.get("message")],
        "actions": list(dict.fromkeys(actions)),
    }


def trim_working_set() -> bool:
    """Ask Windows to release unused pages of this process back to the OS."""
    if sys.platform != "win32":
        return False
    try:
        handle = ctypes.windll.kernel32.GetCurrentProcess()
        if ctypes.windll.psapi.EmptyWorkingSet(handle):
            return True
    except Exception:
        pass
    try:
        handle = ctypes.windll.kernel32.GetCurrentProcess()
        ctypes.windll.kernel32.SetProcessWorkingSetSize(handle, ctypes.c_size_t(-1), ctypes.c_size_t(-1))
        return True
    except Exception:
        return False


def clear_caches() -> int:
    """Free unused Python objects and drop known feature memo caches."""
    collected = gc.collect()
    for name, module in list(sys.modules.items()):
        if not name.startswith("freefall_pc.features.") or module is None:
            continue
        clear = getattr(module, "clear_cache", None)
        if callable(clear):
            try:
                clear()
            except Exception:
                pass
    return collected


def free_disk_space(max_age_seconds: int = 3600) -> int:
    """Remove only stale Skyfall temporary files. Never touches user documents."""
    removed = 0
    cutoff = time.time() - max(0, int(max_age_seconds))
    try:
        root = Path(tempfile.gettempdir())
        for entry in root.iterdir():
            name = entry.name.lower()
            if not name.startswith(("skyfall-", "freefall-", "jm-voice-", "jm-pr-")):
                continue
            try:
                if entry.stat().st_mtime > cutoff:
                    continue
                if entry.is_dir():
                    shutil.rmtree(entry, ignore_errors=True)
                else:
                    entry.unlink()
                removed += 1
            except OSError:
                continue
    except Exception:
        pass
    return removed


def self_heal(actions: list[str] | None = None) -> dict:
    """Run safe recovery: trim unused memory, clear caches, drop stale temp files.
    Never deletes user files."""
    wanted = list(actions or ["trim-working-set", "clear-cache"])
    done = []
    collected = 0
    if "clear-cache" in wanted:
        collected = clear_caches()
        done.append("cleared caches")
    if "trim-working-set" in wanted:
        if trim_working_set():
            done.append("released unused memory")
        else:
            done.append("collected unused objects")
    if "free-disk-space" in wanted:
        freed = free_disk_space()
        if freed:
            done.append(f"removed {freed} stale temporary item" + ("s" if freed != 1 else ""))
    _last_heal.update({"at": time.time(), "actions": done, "collected": collected})
    return {"ok": True, "actions": done, "collected": collected}


def last_heal() -> dict:
    return dict(_last_heal)


def note_api_error(message: str) -> dict:
    """Record a model API failure and say whether it is worth retrying."""
    clean = " ".join(str(message or "").split())[:200]
    _api_errors["count"] += 1
    _api_errors["last"] = clean
    _api_errors["last_at"] = time.time()
    return classify_api_failure(clean)


def recent_api_errors(max_age_seconds: float = 600.0) -> int:
    """Failures in the recent window only, so an old failure never stays an alarm."""
    if not _api_errors["count"]:
        return 0
    if time.time() - float(_api_errors.get("last_at") or 0.0) > max_age_seconds:
        return 0
    return int(_api_errors["count"])


def classify_api_failure(message: str) -> dict:
    low = str(message or "").lower()
    if any(word in low for word in ("401", "unauthorized", "invalid key", "api_key_invalid", "authentication")):
        return {"retryable": False, "action": "check_key",
                "message": "The key was refused. Check it in Settings, then try again."}
    if any(word in low for word in ("403", "forbidden", "permission")):
        return {"retryable": False, "action": "check_access",
                "message": "This key cannot use this model. Check its access or choose another model."}
    if any(word in low for word in ("402", "insufficient", "quota", "429", "rate limit", "rate_limit")):
        return {"retryable": True, "action": "wait",
                "message": "The service is limiting this key or it is out of credit. Wait a moment, then try again."}
    if any(word in low for word in ("timeout", "timed out", "connection", "connecterror", "network",
                                    "500", "502", "503", "504", "529", "overloaded", "unavailable")):
        return {"retryable": True, "action": "retry",
                "message": "The service did not answer in time. Check the connection, then try again."}
    if any(word in low for word in ("404", "not found", "model_not_found", "does not exist")):
        return {"retryable": False, "action": "check_model",
                "message": "The service does not know this model name. Check it in Settings."}
    return {"retryable": True, "action": "retry",
            "message": "The model request failed. Try again once; if it repeats, check Settings."}


def health_checks() -> list[dict]:
    """Fast automated integration checks. No network and no task or screen data."""
    checks: list[dict] = []

    def add(name: str, fn) -> None:
        try:
            ok, detail = fn()
        except Exception as exc:  # noqa: BLE001 - a health check never stops Skyfall
            ok, detail = False, f"Could not run ({type(exc).__name__})."
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:160]})

    def local_memory():
        text = "skyfall-health-" + str(int(time.time()))
        sealed = local_crypto.seal_text(text)
        opened = local_crypto.open_text(sealed)
        if local_crypto.dpapi_available():
            if not local_crypto.is_encrypted(sealed) or opened != text:
                return False, "Local encryption round trip failed."
            return True, "Encrypted local memory ready."
        return opened == text, "Local memory ready (plain on this platform)."

    def data_folder():
        with tempfile.NamedTemporaryFile(prefix="skyfall-health-", delete=True) as fh:
            fh.write(b"ok")
            fh.flush()
            fh.seek(0)
            if fh.read() != b"ok":
                return False, "Temporary files could not be read back."
        return True, "Data folder is writable."

    def obscura_browser():
        from . import obscura
        st = obscura.status()
        if st.get("found"):
            version = st.get("version") or "unknown version"
            return True, f"Obscura {version} ready."
        return False, "Obscura browser not found."

    def offline_speech():
        from . import offline_speech
        return True, f"Offline speech helper ready ({offline_speech.SPEC})."

    def privacy_redaction():
        from freefall.redact import redact
        sample = redact("key sk-1234567890abcdefghijklmnopqrstuvwxyz")
        return "sk-1234567890abcdefghijklmnopqrstuvwxyz" not in sample, "Secret redaction active."

    from freefall import local_crypto

    add("Local memory", local_memory)
    add("Data folder", data_folder)
    add("Secret redaction", privacy_redaction)
    add("Obscura browser", obscura_browser)
    add("Offline speech", offline_speech)
    return checks


def health_report(data_dir: str | Path | None = None, heal: bool = True) -> dict:
    snapshot = system_summary(data_dir)
    snapshot["api_errors"] = recent_api_errors()
    verdict = evaluate(snapshot)
    checks = health_checks()
    healed = {"ok": True, "actions": [], "collected": 0}
    safe_actions = [a for a in verdict["actions"] if a in ("trim-working-set", "clear-cache", "free-disk-space")]
    if heal and safe_actions:
        healed = self_heal(safe_actions)
    healthy = all(c["ok"] for c in checks)
    level = verdict["level"]
    if not healthy and level == "ok":
        level = "warning"
    parts = []
    if not healthy:
        bad = ", ".join(c["name"] for c in checks if not c["ok"])
        parts.append("Health checks need attention: " + bad + ".")
    else:
        parts.append("All health checks passed.")
    if verdict["messages"]:
        parts.append(" ".join(verdict["messages"]))
    if healed["actions"]:
        parts.append("Self-healing " + " and ".join(healed["actions"]) + ".")
    if not parts:
        parts.append("System resources are normal.")
    return {
        "ok": True,
        "level": level,
        "status": " ".join(parts)[:400],
        "snapshot": snapshot,
        "anomalies": verdict["messages"],
        "checks": checks,
        "healed": bool(healed["actions"]),
        "actions": healed["actions"],
        "last_heal": last_heal(),
    }


# ---- settings queries -------------------------------------------------------

@hooks.settings_query("resource_status")
def query_resources(args):
    return system_summary()


@hooks.settings_query("system-health")
def query_system_health(args):
    data_dir = None
    if args and len(args) == 1:
        data_dir = args[0]
    return health_report(data_dir)


# ---- API failure observation ------------------------------------------------

_MODEL_FAILURE_HINTS = ("model call failed", "rate limit", "quota", "unauthorized",
                        "invalid key", "timed out", "connection", "overloaded",
                        "why the model", "could not answer")


@hooks.on_brain_message("error")
def observe_api_error(ctx, event):
    """Count model request failures so the monitor can detect them. Never alters the event."""
    try:
        data = event.get("data") if isinstance(event, dict) else None
        message = str((data or {}).get("message", "")) if isinstance(data, dict) else ""
        if any(hint in message.lower() for hint in _MODEL_FAILURE_HINTS):
            note_api_error(message)
    except Exception:
        pass
    return None


# ---- active monitoring during a task ----------------------------------------

async def _monitor(ctx) -> None:
    last_level = "ok"
    try:
        while not ctx.stopping:
            snapshot = system_summary(getattr(getattr(ctx, "config", None), "data_dir", None))
            snapshot["api_errors"] = recent_api_errors()
            verdict = evaluate(snapshot)
            if verdict["actions"]:
                heal_actions = [a for a in verdict["actions"]
                                if a in ("trim-working-set", "clear-cache", "free-disk-space")]
                if heal_actions:
                    healed = self_heal(heal_actions)
                    text = " ".join(verdict["messages"])
                    if healed["actions"]:
                        text = (text + " " + " and ".join(healed["actions"]).capitalize() + ".").strip()
                    ctx.emit("resource.status", text[:300], level=verdict["level"],
                             actions=healed["actions"], snapshot=snapshot)
                    last_level = verdict["level"]
                elif verdict["level"] != "ok" and verdict["level"] != last_level:
                    ctx.emit("resource.status", " ".join(verdict["messages"])[:300], level=verdict["level"])
                    last_level = verdict["level"]
            elif last_level != "ok":
                ctx.emit("resource.status", "System resources are back to normal.", level="ok")
                last_level = "ok"
            await asyncio.sleep(MONITOR_SECONDS)
    except asyncio.CancelledError:
        return
    except Exception as exc:  # noqa: BLE001 - monitoring is optional
        events.log("resource monitor failed: " + repr(exc)[:200])


@hooks.on_start
async def start_monitor(ctx):
    if ctx.request.get("setup_ping") is True or ctx.request.get("vendor") in ("controls", "fake"):
        return
    try:
        loop = asyncio.get_running_loop()
        ctx.state["resource_monitor"] = loop.create_task(_monitor(ctx))
    except RuntimeError:
        pass


@hooks.on_end
async def stop_monitor(ctx, outcome):
    task = ctx.state.pop("resource_monitor", None)
    if task is None:
        return
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    except Exception:
        pass
