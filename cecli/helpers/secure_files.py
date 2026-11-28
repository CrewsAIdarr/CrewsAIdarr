"""Private-file helpers (security fix slice C, C-M1).

Secret-bearing files (API keys, tokens, session payloads, memory/scheduler
databases, prompt history) must not land world-readable under the usual
``umask 022``. These helpers create parent directories ``0700`` and files
``0600``, tightening pre-existing permissions instead of only setting them
on creation, so a file first written before this fix is repaired on the
next write.
"""

from __future__ import annotations

import os
from pathlib import Path

PRIVATE_FILE_MODE = 0o600
PRIVATE_DIR_MODE = 0o700


def ensure_private_dir(path: Path | str) -> Path:
    """Create ``path`` (and parents) and tighten it to mode 0700.

    Only ever removes group/other permission bits; a directory that is
    already 0700 (or stricter) is left untouched.
    """
    directory = Path(path)
    directory.mkdir(parents=True, exist_ok=True)
    _tighten(directory, PRIVATE_DIR_MODE)
    return directory


def tighten_file_mode(path: Path | str, mode: int = PRIVATE_FILE_MODE) -> None:
    """Remove group/other permission bits from an existing file."""
    _tighten(Path(path), mode)


def _tighten(path: Path, mode: int) -> None:
    try:
        current = path.stat().st_mode & 0o777
    except OSError:
        return
    if current & ~mode:
        try:
            os.chmod(path, current & mode)
        except OSError:
            pass


def open_private(path: Path | str, mode: str = "w", encoding: str = "utf-8"):
    """Open ``path`` for writing, creating it with mode 0600.

    The file is created with ``os.open(..., 0o600)`` so there is no window
    where it exists as 0644, and a pre-existing file is tightened to 0600
    after opening. Text mode only; pass ``mode="wb"`` for bytes.
    """
    target = Path(path)
    ensure_private_dir(target.parent)
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
    if "a" in mode:
        flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND
    fd = os.open(target, flags, PRIVATE_FILE_MODE)
    try:
        tighten_file_mode(target)
        if "b" in mode:
            return os.fdopen(fd, mode)
        return os.fdopen(fd, mode, encoding=encoding)
    except BaseException:
        os.close(fd)
        raise


def write_private_text(path: Path | str, text: str, encoding: str = "utf-8") -> None:
    """Atomically replace ``path`` with ``text`` at mode 0600.

    Writes a sibling temp file created 0600 and renames it over the target,
    so a crash never leaves a truncated secret file behind.
    """
    import tempfile

    target = Path(path)
    ensure_private_dir(target.parent)
    handle = tempfile.NamedTemporaryFile(
        "w", encoding=encoding, dir=str(target.parent), delete=False, suffix=".tmp"
    )
    try:
        with handle:
            handle.write(text)
        tighten_file_mode(handle.name)
        os.replace(handle.name, target)
    except BaseException:
        try:
            os.unlink(handle.name)
        except OSError:
            pass
        raise


def write_private_bytes(path: Path | str, data: bytes) -> None:
    """Atomically replace ``path`` with ``data`` at mode 0600 (see above)."""
    import tempfile

    target = Path(path)
    ensure_private_dir(target.parent)
    handle = tempfile.NamedTemporaryFile(
        "wb", dir=str(target.parent), delete=False, suffix=".tmp"
    )
    try:
        with handle:
            handle.write(data)
        tighten_file_mode(handle.name)
        os.replace(handle.name, target)
    except BaseException:
        try:
            os.unlink(handle.name)
        except OSError:
            pass
        raise
