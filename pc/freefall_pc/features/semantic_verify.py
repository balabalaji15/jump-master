"""Autonomous semantic verification helper (req #63).

Cross-checks claimed step outcomes against observed UI/state evidence tokens
so Skyfall honestly labels results as ``verified``, ``partial``, or ``unverified``.
"""

from __future__ import annotations

from freefall_pc import hooks


def verify_outcome(expected_terms: list[str], observed_text: str) -> dict:
    haystack = (observed_text or "").lower()
    terms = [str(t).strip().lower() for t in (expected_terms or []) if str(t).strip()]
    if not terms:
        return {"status": "unverified", "matched": [], "missing": []}
    matched = [t for t in terms if t in haystack]
    missing = [t for t in terms if t not in haystack]
    if not missing:
        status = "verified"
    elif matched:
        status = "partial"
    else:
        status = "unverified"
    return {"status": status, "matched": matched, "missing": missing}


@hooks.settings_query("semantic_verify")
def query_verify(args):
    import json

    if len(args) < 2:
        raise ValueError("Provide expected terms JSON and observed text.")
    return verify_outcome(json.loads(args[0]), args[1])
