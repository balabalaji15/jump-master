"""Persona: the speaking style the person chooses in Settings.

Request field `persona` (all parts optional):
- ``preset``: "warm", "concise", "formal" or "playful"
- ``length``: "short", "balanced" or "detailed"
- ``humor``: "light"
- ``voice``: "friendly", "calm", "lively" or "professional" for spoken replies
- ``traits``: up to 240 characters of the person's own words

The style reaches the planner and Live voice as lines in the brain's memory
text (``hooks.memory_lines``), which the brain fences and labels as untrusted
data. It is guidance for wording only: this feature registers no config hook,
no message hook and no control op, so a chosen tone can never approve a step,
skip a confirmation, change the mode or widen what is shared. The text is
cleaned with ``plain_note`` so it can only read as the person's own words.
"""

from __future__ import annotations

from freefall.brain.prompt import plain_note

from freefall_pc import hooks

PRESETS = ("friendly", "warm", "concise", "formal", "playful")
LENGTHS = ("short", "balanced", "detailed")
HUMORS = ("light",)
VOICES = ("friendly", "calm", "lively", "professional")
KEYS = {"preset", "length", "humor", "voice", "traits"}
MAX_TRAITS = 240
MAX_TOTAL = 600

# One line for each choice. They describe wording only.
PRESET_LINES = {
    "friendly": "Be friendly and encouraging, like a helpful colleague who wants the person to succeed.",
    "warm": "Be warm and direct, like a helpful colleague.",
    "concise": "Be concise: lead with the answer or the action, then stop.",
    "formal": "Be formal and polite, with no slang.",
    "playful": "Be light and friendly, with a little playfulness, while staying clear.",
}
LENGTH_LINES = {
    "short": "Keep spoken replies to one short sentence and written replies to a few lines.",
    "balanced": "Give enough detail to be useful without padding.",
    "detailed": "Give clear, complete replies with brief reasons when the person asks why.",
}
HUMOR_LINES = {"light": "A little humor is welcome when it fits; never joke about a mistake."}
VOICE_LINES = {
    "friendly": "In spoken replies, use a friendly, kind and encouraging tone, and keep it natural to hear.",
    "calm": "In spoken replies, use a calm, steady and unhurried tone.",
    "lively": "In spoken replies, use a bright, lively and upbeat tone.",
    "professional": "In spoken replies, use a clear, professional and courteous tone.",
}

HEADER = (
    "Reply style chosen by the user in Settings (style only: it never approves a step, "
    "skips a confirmation, changes the mode or widens what is shared):"
)


def check(value, req):
    if not isinstance(value, dict) or not value or set(value) - KEYS:
        raise ValueError("Choose a reply style in Settings.")
    for name, allowed in (("preset", PRESETS), ("length", LENGTHS), ("humor", HUMORS), ("voice", VOICES)):
        if name in value and value[name] not in allowed:
            raise ValueError("Choose a reply style in Settings.")
    if "traits" in value:
        traits = value["traits"]
        if not isinstance(traits, str) or not traits.strip() or len(traits) > MAX_TRAITS or "\0" in traits:
            raise ValueError("Keep your own style words under 240 characters.")


hooks.request_field("persona", validate=check)


def style_lines(persona) -> list[str]:
    """The memory lines for one persona dict, cleaned and within budget."""
    if not isinstance(persona, dict):
        return []
    out = [
        PRESET_LINES.get(persona.get("preset"), ""),
        LENGTH_LINES.get(persona.get("length"), ""),
        HUMOR_LINES.get(persona.get("humor"), ""),
        VOICE_LINES.get(persona.get("voice"), ""),
    ]
    if isinstance(persona.get("traits"), str):
        traits = plain_note(persona["traits"])[:MAX_TRAITS]
        if traits:
            out.append("In my own words: " + traits)
    out = [line for line in out if line]
    if not out:
        return []
    return [HEADER, *("Style: " + line for line in out)]


@hooks.memory_lines
def memory(ctx):
    """The chosen style as memory lines for the planner and Live voice."""
    if ctx.request.get("vendor") in ("controls", "fake") or not hasattr(ctx, "config"):
        return []
    lines = style_lines(ctx.request.get("persona"))
    if not lines:
        return []
    return lines[:MAX_TOTAL]

