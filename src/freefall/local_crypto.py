"""Local encryption at rest for Skyfall memory and conversation files.

On Windows, payloads are sealed with DPAPI (``CryptProtectData`` /
``CryptUnprotectData``) bound to the current Windows user account — the same
protection Skyfall uses for ``settings.dat``. No extra third-party packages are
required.

Encrypted values carry an explicit prefix (``skyfall-dpapi:v1:<base64>``).
Readers transparently accept both encrypted values and legacy plaintext files
so existing data stays readable and is upgraded on the next write.
"""

from __future__ import annotations

import base64
import os
import sys

PREFIX = "skyfall-dpapi:v1:"
_ENTROPY = b"Skyfall.LocalMemory.v1"


def dpapi_available() -> bool:
    """True when Windows DPAPI can be called in this process."""
    return sys.platform == "win32" and os.environ.get("SKYFALL_DISABLE_DPAPI", "") != "1"


def _win32_crypt(data: bytes, *, decrypt: bool) -> bytes:
    """Call Windows CryptProtectData or CryptUnprotectData via ctypes."""
    import ctypes
    from ctypes import wintypes

    class _DataBlob(ctypes.Structure):
        _fields_ = [
            ("cbData", wintypes.DWORD),
            ("pbData", ctypes.POINTER(ctypes.c_char)),
        ]

    def _to_blob(raw: bytes) -> tuple[_DataBlob, ctypes.Array]:
        buf = ctypes.create_string_buffer(raw, len(raw))
        blob = _DataBlob(len(raw), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
        return blob, buf

    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    crypt_ui_forbidden = 0x1

    in_blob, _in_buf = _to_blob(data)
    ent_blob, _ent_buf = _to_blob(_ENTROPY)
    out_blob = _DataBlob()

    if decrypt:
        ok = crypt32.CryptUnprotectData(
            ctypes.byref(in_blob),
            None,
            ctypes.byref(ent_blob),
            None,
            None,
            crypt_ui_forbidden,
            ctypes.byref(out_blob),
        )
    else:
        ok = crypt32.CryptProtectData(
            ctypes.byref(in_blob),
            "Skyfall local memory",
            ctypes.byref(ent_blob),
            None,
            None,
            crypt_ui_forbidden,
            ctypes.byref(out_blob),
        )
    if not ok:
        raise OSError("Windows DPAPI operation failed")
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree(out_blob.pbData)


def is_encrypted(text: str) -> bool:
    """True when ``text`` carries the Skyfall DPAPI envelope prefix."""
    return isinstance(text, str) and text.startswith(PREFIX)


def seal_text(plaintext: str) -> str:
    """Encrypt ``plaintext`` with DPAPI on Windows, returning a prefixed string.

    On non-Windows platforms (or when DPAPI is explicitly disabled for tests),
    returns ``plaintext`` unchanged so cross-platform tests stay runnable.
    """
    if not isinstance(plaintext, str):
        raise TypeError("seal_text expects a str")
    if is_encrypted(plaintext):
        return plaintext
    if not dpapi_available():
        return plaintext
    raw = plaintext.encode("utf-8")
    sealed = _win32_crypt(raw, decrypt=False)
    return PREFIX + base64.b64encode(sealed).decode("ascii")


def open_text(stored: str) -> str:
    """Decrypt a DPAPI-sealed string, or return legacy plaintext as-is.

    Raises ``ValueError`` when a prefixed value cannot be decrypted.
    """
    if not isinstance(stored, str):
        raise ValueError("stored value must be text")
    stripped = stored.strip()
    if not is_encrypted(stripped):
        return stored
    if not dpapi_available():
        raise ValueError("cannot decrypt Windows DPAPI memory on this platform")
    b64 = stripped[len(PREFIX) :]
    try:
        blob = base64.b64decode(b64.encode("ascii"), validate=True)
        raw = _win32_crypt(blob, decrypt=True)
        return raw.decode("utf-8")
    except Exception as exc:
        raise ValueError(f"cannot decrypt local memory: {exc}") from exc
