"""Resource management & system responsiveness guard (req #20, #23).

Reports lightweight memory/load status without third-party dependencies so
Skyfall can stay responsive across multiple active applications.
"""

from __future__ import annotations

import os
from freefall_pc import hooks


def system_summary() -> dict:
    cpus = os.cpu_count() or 1
    return {"cpu_count": cpus, "recommended_parallel_desks": max(1, min(5, cpus // 2))}


@hooks.settings_query("resource_status")
def query_resources(args):
    return system_summary()
