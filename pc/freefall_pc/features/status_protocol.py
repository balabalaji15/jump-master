"""Technical Status Confirmation Protocol wording.

The exact confirmation words shown or spoken when a status is confirmed:
Done, Command executed, Access granted. Internal states are translated into
plain spoken language so the person hears the result, not a machine code.
"""

from __future__ import annotations

DONE = "Done"
COMMAND_EXECUTED = "Command executed"
ACCESS_GRANTED = "Access granted"
PROTOCOL = (DONE, COMMAND_EXECUTED, ACCESS_GRANTED)

_ALIASES = {
    "done": DONE, "complete": DONE, "completed": DONE, "finished": DONE,
    "command executed": COMMAND_EXECUTED, "executed": COMMAND_EXECUTED,
    "ran": COMMAND_EXECUTED, "success": COMMAND_EXECUTED,
    "access granted": ACCESS_GRANTED, "granted": ACCESS_GRANTED,
    "approved": ACCESS_GRANTED, "allowed": ACCESS_GRANTED,
}

_PLAIN = {
    "done": "The task is complete.",
    "completed": "The task is complete.",
    "command executed": "The command ran successfully.",
    "executed": "The command ran successfully.",
    "access granted": "Access is allowed.",
    "access_granted": "Access is allowed.",
    "running": "The task is running.",
    "waiting": "Waiting for the next step.",
    "stopped": "The task stopped.",
    "failed": "That did not work. Check the details and try again.",
    "error": "Something went wrong. Check the details and try again.",
    "paused": "The task is paused.",
}


def confirmation(status: object) -> str:
    """The exact protocol phrase for a status, or empty when it has no protocol phrase."""
    key = " ".join(str(status or "").lower().replace("_", " ").replace("-", " ").split())
    return _ALIASES.get(key, "")


def natural_status(status: object, detail: object = "") -> str:
    """Plain spoken feedback for an internal status. Never exposes raw codes."""
    key = str(status or "").strip().lower()
    line = _PLAIN.get(key) or _PLAIN.get(key.replace("_", " "))
    if not line:
        line = "The status changed. Check the screen for the result."
    extra = " ".join(str(detail or "").split())[:160]
    return (line + " " + extra).strip() if extra and extra.lower() not in line.lower() else line
