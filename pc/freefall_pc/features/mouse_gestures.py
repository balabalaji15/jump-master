"""Mouse gesture control recognizer (req #10).

Classifies simple pointer stroke sequences ``[(x, y), ...]`` into named
gestures (``left``, ``right``, ``up``, ``down``, ``L``, ``Z``) mapped to
customizable desktop navigation actions.
"""

from __future__ import annotations

import json
import math

from freefall_pc import hooks

DEFAULT_ACTIONS = {
    "left": "navigate_back",
    "right": "navigate_forward",
    "up": "maximize_window",
    "down": "minimize_window",
    "L": "close_tab",
    "Z": "stop_task",
}


def _direction(dx: float, dy: float) -> str:
    if abs(dx) >= abs(dy):
        return "right" if dx >= 0 else "left"
    return "down" if dy >= 0 else "up"


def recognize_gesture(points: list[tuple[float, float]] | list[list[float]], min_dist: float = 24.0) -> str | None:
    """Classify a stroke into a simple named gesture, or ``None`` if too short."""
    if not points or len(points) < 2:
        return None
    segments: list[str] = []
    anchor = points[0]
    for pt in points[1:]:
        dx, dy = float(pt[0]) - float(anchor[0]), float(pt[1]) - float(anchor[1])
        if math.hypot(dx, dy) >= min_dist:
            d = _direction(dx, dy)
            if not segments or segments[-1] != d:
                segments.append(d)
            anchor = pt
    if not segments:
        return None
    if len(segments) == 1:
        return segments[0]
    if segments == ["down", "right"]:
        return "L"
    if segments == ["right", "down", "right"] or segments == ["right", "left", "right"]:
        return "Z"
    return segments[0]


@hooks.settings_query("recognize_gesture")
def query_gesture(args):
    if not args:
        raise ValueError("Provide gesture points as JSON.")
    pts = json.loads(args[0])
    gesture = recognize_gesture(pts)
    return {"gesture": gesture, "action": DEFAULT_ACTIONS.get(gesture, "") if gesture else ""}
