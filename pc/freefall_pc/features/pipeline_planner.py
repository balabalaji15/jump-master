"""Pipeline-driven task decomposition & capability negotiation (req #45, #58).

Splits multi-step spoken instructions into structured ordered pipeline steps
and reports available local capabilities (DPAPI, UIA, MCP, local STT, desks).
"""

from __future__ import annotations

import re

from freefall import local_crypto
from freefall_pc import hooks

_SPLIT_RE = re.compile(r"\s*(?:,|;|\band then\b|\bthen\b|\bafter that\b)\s*", re.IGNORECASE)


def decompose_pipeline(instruction: str) -> list[dict]:
    parts = [p.strip(" .") for p in _SPLIT_RE.split(instruction or "") if p.strip(" .")]
    return [{"step": i + 1, "action": p, "state": "pending"} for i, p in enumerate(parts)]


def negotiate_capabilities() -> dict:
    return {
        "dpapi": local_crypto.dpapi_available(),
        "mcp": True,
        "local_stt": True,
        "uia": True,
        "desks": True,
    }


@hooks.settings_query("decompose_pipeline")
def query_pipeline(args):
    text = args[0] if args else ""
    return {"steps": decompose_pipeline(text), "capabilities": negotiate_capabilities()}
