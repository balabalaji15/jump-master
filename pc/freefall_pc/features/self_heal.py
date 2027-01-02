"""Autonomous self-healing routines and predictive resource allocation.

Provides lightweight, deterministic recovery playbooks for common desktop
automation faults (``stale_target``, ``timeout``, ``popup_block``,
``network_drop``) and predicts recommended concurrency/cache budgets from
workload labels without third-party dependencies.
"""

from __future__ import annotations

import json

from freefall_pc import hooks

RECOVERY_STRATEGIES = {
    "stale_target": ["refresh_elements", "re_read_window", "retry_once"],
    "timeout": ["pause_briefly", "check_app_responsive", "retry_with_backoff"],
    "popup_block": ["inspect_modal", "ask_user_if_destructive", "resume_task"],
    "network_drop": ["switch_to_local_stt", "buffer_commands", "retry_when_online"],
}

WORKLOAD_PROFILES = {
    "idle": {"parallel_desks": 1, "cache_mb": 64, "poll_ms": 1500},
    "coding": {"parallel_desks": 2, "cache_mb": 256, "poll_ms": 750},
    "research": {"parallel_desks": 4, "cache_mb": 384, "poll_ms": 500},
    "heavy": {"parallel_desks": 2, "cache_mb": 512, "poll_ms": 1000},
}


def recover_plan(fault: str) -> list[str]:
    key = (fault or "").strip().lower()
    return list(RECOVERY_STRATEGIES.get(key, ["re_read_screen", "report_to_user"]))


def predict_resources(workload: str = "idle") -> dict:
    key = (workload or "idle").strip().lower()
    profile = dict(WORKLOAD_PROFILES.get(key, WORKLOAD_PROFILES["idle"]))
    profile["workload"] = key if key in WORKLOAD_PROFILES else "idle"
    return profile


@hooks.settings_query("self_heal_plan")
def query_heal(args):
    fault = args[0] if args else ""
    return {"fault": fault, "steps": recover_plan(fault)}


@hooks.settings_query("predictive_plan")
def query_predict(args):
    workload = args[0] if args else "idle"
    return predict_resources(workload)
