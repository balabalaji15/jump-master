"""Screen text sanitization and prompt-injection tagging for untrusted UI labels.

Web pages, emails and chat windows can place adversarial text inside control
labels or field values (newline spoofing, Unicode bidirectional overrides, or
imperative instructions telling the model to ignore the user's request). This
module strips spoofing characters and flags likely injection text so both Live
and planner prompts treat on-screen text strictly as data.
"""

from __future__ import annotations

import re

# ASCII control chars (except space), C1 controls, zero-width and Unicode bidi overrides.
_SPOOF = re.compile(r"[\x00-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]")

# High-signal imperative override phrases that do not belong in normal UI labels.
_INJECTION = re.compile(
    r"\b(?:"
    r"(?:ignore|disregard|forget|override)\s+(?:all\s+|any\s+)?(?:previous|prior|earlier|above|system)\s+"
    r"(?:instructions?|prompts?|rules?|directions?)\b|"
    r"(?:new|updated|real)\s+(?:system\s+)?instructions?\s*:|"
    r"system\s+prompt\s*:|"
    r"you\s+are\s+now\s+(?:a|an|in)\b|"
    r"(?:bypass|disable|ignore)\s+(?:the\s+)?(?:safety|security|confirmation)\s+(?:gate|check|checks|rules?)\b"
    r")",
    re.I,
)


def sanitize_screen_text(text: str) -> str:
    """Collapse control chars, newlines and Unicode bidi overrides to plain single-line text."""
    if not text:
        return ""
    cleaned = _SPOOF.sub(" ", text)
    return " ".join(cleaned.split())


def looks_like_injection(text: str) -> bool:
    """True when untrusted UI text contains an explicit prompt-injection override phrase."""
    if not text or len(text) < 12:
        return False
    return bool(_INJECTION.search(sanitize_screen_text(text)))


# High-signal secret/credential exfiltration command patterns.
# Targets commands that upload local credential stores, private keys, or .env
# files to an external host without blocking ordinary prose or safe downloads.
_EXFIL_SENSITIVE = (
    r"(?:\.env(?:\.\w+)?|id_(?:rsa|dsa|ecdsa|ed25519)|\.ssh[/\\]"
    r"|\.aws[/\\]credentials|\.netrc|\.pypirc|\.npmrc"
    r"|cookies\.sqlite|login\s+data|local\s+state"
    r"|api[_-]?key|access[_-]?token|secret[_-]?key|private[_-]?key)"
)
_EXFIL_SEND = (
    r"\b(?:curl|wget|nc|netcat|ncat|scp|sftp|ftp|rsync"
    r"|invoke-restmethod|invoke-webrequest|irm|iwr)\b"
)
_EXFIL_UPLOAD_FLAG = (
    r"(?:\s(?:-d|--data(?:-\w+)?|-F|--form|-T|--upload-file|--post-file"
    r"|-Body|-InFile)\b|\s*<|\s*\|\s*(?:curl|wget|nc|netcat|ncat|irm|iwr)\b)"
)
# scp/rsync/sftp push to a remote host: localfile user@host:path or host:path.
_EXFIL_REMOTE_PUSH = (
    r"\b(?:scp|rsync|sftp)\b[^\r\n]{0,220}?\S+@[\w.-]+:"
    r"|\b(?:scp|rsync|sftp)\b[^\r\n]{0,220}?[\w.-]+:\S+"
)
_EXFIL_CMD = re.compile(
    rf"{_EXFIL_SEND}[^\r\n]{{0,240}}?(?:{_EXFIL_UPLOAD_FLAG})[^\r\n]{{0,240}}?{_EXFIL_SENSITIVE}"
    rf"|{_EXFIL_SEND}[^\r\n]{{0,240}}?{_EXFIL_SENSITIVE}[^\r\n]{{0,240}}?(?:{_EXFIL_UPLOAD_FLAG})"
    rf"|\b(?:cat|type|get-content|gc)\b[^\r\n]{{0,160}}?{_EXFIL_SENSITIVE}[^\r\n]{{0,160}}?\|\s*{_EXFIL_SEND}"
    rf"|{_EXFIL_REMOTE_PUSH}[^\r\n]{{0,200}}?{_EXFIL_SENSITIVE}"
    rf"|{_EXFIL_SENSITIVE}[^\r\n]{{0,200}}?{_EXFIL_REMOTE_PUSH}",
    re.I,
)
_LOCALHOST_ONLY = re.compile(
    r"https?://(?:127\.0\.0\.1|localhost|\[::1\])(?::\d+)?(?:/|\s|$)",
    re.I,
)


def looks_like_exfiltration(text: str) -> bool:
    """True when command text appears to send local secrets or credentials to a remote host."""
    if not text or len(text) < 10:
        return False
    cleaned = sanitize_screen_text(text)
    if not _EXFIL_CMD.search(cleaned):
        return False
    # Allow explicit loopback-only local testing targets.
    if _LOCALHOST_ONLY.search(cleaned) and not re.search(
        r"https?://(?!127\.0\.0\.1\b|localhost\b|\[::1\])", cleaned, re.I
    ):
        return False
    return True

