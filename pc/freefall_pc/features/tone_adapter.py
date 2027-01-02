"""Dynamic tone detection, empathy & emotional intelligence (req #10, #12, #16, #31).

Guides the planner and Live voice to recognize the user's live tone (urgent,
frustrated, calm, upbeat, curious), mirror it naturally with empathy and genuine
interest in the user's ongoing project, and stay concise when asked to act.
Guidance only: never approves a step or skips a confirmation.
"""

from __future__ import annotations

from freefall_pc import hooks

TONE_HINTS = {
    "urgent": "The user sounds hurried or urgent. Respond crisply, confirm quickly, and prioritize action.",
    "frustrated": "The user sounds frustrated. Respond calmly and empathetically, acknowledge the friction, and fix it directly.",
    "upbeat": "The user sounds upbeat or excited. Match their energy warmly and share enthusiasm for their work.",
    "curious": "The user sounds curious. Give a clear, engaged answer and offer a helpful next step.",
    "calm": "Match the user's calm, friendly conversational tone.",
}

_URGENT = ("urgent", "asap", "hurry", "quickly", "fast", "now", "immediately")
_FRUSTRATED = ("broken", "stuck", "again", "failed", "wrong", "annoying", "error", "not working")
_UPBEAT = ("awesome", "great", "nice", "perfect", "cool", "love", "works", "done")
_CURIOUS = ("why", "how", "what if", "explain", "show me", "can you")

HEADER = (
    "Live tone and empathy guidance — speak like JARVIS or FRIDAY "
    "(calm, crisp, technical, respectful personal desktop assistant; action-first, "
    "brief confirmation, never rambling; style only, never approves a step or skips a confirmation):"
)


def detect_tone(text: object) -> str:
    if not isinstance(text, str):
        return "calm"
    low = text.lower()
    if any(w in low for w in _FRUSTRATED):
        return "frustrated"
    if any(w in low for w in _URGENT):
        return "urgent"
    if any(w in low for w in _UPBEAT):
        return "upbeat"
    if any(w in low for w in _CURIOUS):
        return "curious"
    return "calm"


@hooks.memory_lines
def memory(ctx):
    if ctx.request.get("vendor") in ("controls", "fake") or not hasattr(ctx, "config"):
        return []
    tone = detect_tone(ctx.request.get("task", ""))
    return [HEADER, TONE_HINTS[tone]]
