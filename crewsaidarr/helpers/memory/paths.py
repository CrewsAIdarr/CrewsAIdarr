"""Per-project memory paths (Phase 0 security gate G3).

All memory lives under the project root, in ``{root}/.crewsaidarr/``:
directories 0700, files 0600. No CrewAI default global path is ever
consulted, and no storage-dir environment default is ever read — the
project root is the only input.

This reuses the Memorizer's scheme: the SQLite fact store already lives
at ``{root}/.crewsaidarr/memory.v<SCHEMA_VERSION>/cache.db`` with a 0700
parent and 0600 files (see ``crewsaidarr.helpers.memory.db``). The
helpers here are the shared path layer for that store and for the future
LanceDB store (Phase 5): ``memory_root_path`` is the pure path
computation, ``memory_root`` / ``lancedb_dir`` create their directories
0700, and ``private_umask`` restricts the umask for windows in which a
store creates its own files (LanceDB creates files itself, so the umask
— not just the directory mode — is what keeps them private).
"""

from __future__ import annotations

import contextlib
import os
from pathlib import Path
from typing import Iterator

from crewsaidarr.helpers.secure_files import ensure_private_dir

CREWSAIDARR_DIR_NAME = ".crewsaidarr"
LANCEDB_DIR_NAME = "lancedb"


def memory_root_path(root: Path | str | None = None) -> Path:
    """Return the per-project memory directory path, without creating it.

    Pure path computation: ``{root}/.crewsaidarr`` (or the current
    working directory when no root is given). Callers that need the
    directory to exist use :func:`memory_root`.
    """
    base = Path(root) if root is not None else Path.cwd()
    return base / CREWSAIDARR_DIR_NAME


def memory_root(root: Path | str | None = None) -> Path:
    """Create (0700) and return the per-project memory directory."""
    return ensure_private_dir(memory_root_path(root))


def lancedb_dir(root: Path | str | None = None) -> Path:
    """Create (0700) and return the per-project LanceDB directory."""
    return ensure_private_dir(memory_root(root) / LANCEDB_DIR_NAME)


@contextlib.contextmanager
def private_umask() -> Iterator[None]:
    """Run the enclosed block with a 0700-style umask, then restore it.

    Files created inside the block (e.g. by a LanceDB store) get no
    group/other permission bits. The previous umask is always restored,
    even if the block raises.
    """
    previous = os.umask(0o077)
    try:
        yield
    finally:
        os.umask(previous)


def prepare_lancedb_dir(root: Path | str | None = None) -> Path:
    """Create the LanceDB directory (0700) under a restricted umask.

    The directory itself is tightened to 0700; creating it under
    ``private_umask`` also keeps anything the filesystem creates
    alongside it private. Callers creating the store itself should wrap
    that creation in :func:`private_umask` too.
    """
    with private_umask():
        path = lancedb_dir(root)
    os.chmod(path, 0o700)
    return path
