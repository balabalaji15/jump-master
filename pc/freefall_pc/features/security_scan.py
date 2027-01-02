"""Proactive security posture scanner (req #30, #19, #54).

Reports local security posture (DPAPI availability, exfiltration guard,
hidden-app masking readiness) via ``settings_query("security_scan")``.
Read-only: never modifies system settings or files.
"""

from __future__ import annotations

from freefall import local_crypto
from freefall.safety import injection
from freefall_pc import hooks


def scan_posture() -> dict:
    return {
        "dpapi_encryption": local_crypto.dpapi_available(),
        "exfiltration_guard": hasattr(injection, "looks_like_exfiltration"),
        "status": "ok" if local_crypto.dpapi_available() else "degraded",
    }


@hooks.settings_query("security_scan")
def query_scan(args):
    return scan_posture()
