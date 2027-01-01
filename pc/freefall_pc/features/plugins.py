"""Modular plugin framework (req #30).

Skyfall's features are self-contained modules under ``freefall_pc.features``,
loaded once in sorted name order by ``hooks.load_features``. Each one declares
the request fields, hooks and settings queries it owns, so a feature can be
added, removed or edited without touching the core worker — that is the plugin
framework. This module makes it explicit:

- it registers a ``plugins`` request field (a list of plugin names the person
  enabled in Settings, validated against the loaded feature set);
- it exposes ``bridge.py --query plugin_list`` listing every loaded feature
  module and the request fields it declares, for the Settings page and for
  tests;
- it never approves a step, skips a confirmation, changes the mode or widens
  what is shared.

Everything here is read-only guidance.
"""

from __future__ import annotations

import importlib
import pkgutil

from freefall_pc import hooks

MAX_PLUGINS = 32
MAX_NAME = 64


def loaded_plugins() -> list[dict]:
    """One dict per loaded feature module: name and the request fields it
    declares. Safe to show in Settings and to tests."""
    pkg = importlib.import_module("freefall_pc.features")
    out = []
    for m in pkgutil.iter_modules(pkg.__path__):
        if m.name.startswith("_"):
            continue
        try:
            mod = importlib.import_module("freefall_pc.features." + m.name)
        except Exception:
            continue
        fields = sorted(name for name in getattr(mod, "REQUEST_FIELDS", ()))
        out.append({"name": m.name, "fields": fields})
    out.sort(key=lambda d: d["name"])
    return out


def plugin_fields() -> list[str]:
    return sorted({name for p in loaded_plugins() for name in p["fields"]})


def check(value, req):
    if not isinstance(value, list) or len(value) > MAX_PLUGINS:
        raise ValueError("List up to 32 enabled plugins in Settings.")
    known = {p["name"] for p in loaded_plugins()}
    for name in value:
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > MAX_NAME:
            raise ValueError("Each plugin name must be a short label.")
        if name.strip() not in known:
            raise ValueError("Unknown plugin: " + str(name)[:40])


hooks.request_field("plugins", validate=check)


@hooks.settings_query("plugin_list")
def query_plugin_list(args):
    return {"plugins": loaded_plugins()}


# Each feature module that wants to be introspected here sets REQUEST_FIELDS.
REQUEST_FIELDS = ["plugins"]
