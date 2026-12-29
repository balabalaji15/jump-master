"""One-writer locks and atomic replaces for small local stores.

Notes (freefall.app_notes) and sectioned memory (freefall.memory_store) keep
files in the user's data folder. A writer takes an exclusive lock on a lock
file next to its file, writes a temp file in the same folder, and replaces the
old file atomically. On Windows another program can hold a file open for a
moment (a reader, a virus scan), so replace and unlink retry briefly then.
"""

from __future__ import annotations

import os
import time
from contextlib import contextmanager
from pathlib import Path

try:
    import fcntl
except ImportError:  # Windows: msvcrt.locking below instead
    fcntl = None
try:
    import msvcrt
except ImportError:  # macOS and Linux: fcntl.flock above
    msvcrt = None

LOCK_WAIT_S = 10.0  # how long a writer waits for another one on Windows
SHARING_RETRY_S = (0.001, 0.004, 0.016, 0.032, 0.064)


def lock_windows(fd: int, msvcrt_module, wait: float, error: type[Exception], message: str) -> None:
    """The Windows equivalent of flock here: lock the first byte of the lock
    file. LK_NBLCK fails at once while another writer (a process, or another
    handle in this one) holds it, so wait with short sleeps, up to wait."""
    deadline = time.monotonic() + wait
    while True:
        os.lseek(fd, 0, os.SEEK_SET)
        try:
            msvcrt_module.locking(fd, msvcrt_module.LK_NBLCK, 1)
            return
        except OSError:
            if time.monotonic() >= deadline:
                raise error(message) from None
            time.sleep(0.01)


def while_shared(op, retries=SHARING_RETRY_S):
    """Run `op`, retrying when Windows says another program has the file open
    (winerror 5 or 32); any other error is raised at once."""
    for delay in retries:
        try:
            return op()
        except PermissionError as exc:
            if getattr(exc, "winerror", None) not in (5, 32):
                raise
            time.sleep(delay)
    return op()


@contextmanager
def exclusive(
    path: str | Path,
    error: type[Exception],
    message: str,
    *,
    fcntl_module=fcntl,
    msvcrt_module=msvcrt,
    wait: float = LOCK_WAIT_S,
):
    """Hold an exclusive lock on `path` (created owner-only) for the block."""
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        if fcntl_module is not None:
            fcntl_module.flock(fd, fcntl_module.LOCK_EX)
            yield
        elif msvcrt_module is not None:
            lock_windows(fd, msvcrt_module, wait, error, message)
            try:
                yield
            finally:
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt_module.locking(fd, msvcrt_module.LK_UNLCK, 1)
        else:  # no lock call on this system: the atomic replace still keeps the file whole
            yield
    finally:
        os.close(fd)  # closing releases a flock
