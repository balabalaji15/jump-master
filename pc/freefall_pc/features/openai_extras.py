"""OpenAI replies: reasoning effort and reply detail for the OpenAI Responses
model (src/freefall/providers/openai_responses.py).

Request field `openai_extras`: ``{"reasoning": "low" | "medium" | "high",
"verbosity": "low" | "medium" | "high"}`` with at least one key. Only an
OpenAI model request may carry it. The config hook copies the choices onto the
openai_* fields of Config, which the provider sends as ``reasoning.effort``
and ``text.verbosity``; the working-directory config may not set them
(CWD_CONFIG_UNTRUSTED). Nothing here touches a guarded setting: provider,
confirmations, scope and what is shared stay as the request and the core
checks set them.
"""
from __future__ import annotations

from freefall_pc import hooks

LEVELS = ("low", "medium", "high")
KEYS = {"reasoning", "verbosity"}


def check(value, req):
    if not isinstance(value, dict) or not value or set(value) - KEYS:
        raise ValueError("Choose OpenAI reply options in Settings.")
    for key in KEYS:
        if key in value and value[key] not in LEVELS:
            raise ValueError("Choose low, medium or high for OpenAI reply options.")
    if req.get("vendor") != "openai":
        raise ValueError("OpenAI reply options need an OpenAI model in Settings.")


hooks.request_field("openai_extras", validate=check)


@hooks.on_config
def apply(cfg, req):
    extras = req.get("openai_extras")
    if isinstance(extras, dict) and req.get("vendor") == "openai":
        cfg.openai_reasoning_effort = extras.get("reasoning", "")
        cfg.openai_verbosity = extras.get("verbosity", "")
    return None
