"""Tests for the per-project memory paths (Phase 0 gate G3).

Covers: the path layer (0700 dirs, 0600 files, umask handling), the
``db.get_db_path`` refactor (same path string as before), and store
isolation between two same-named repos.
"""

import os
import stat
import sys
from pathlib import Path
from types import SimpleNamespace

from crewsaidarr.helpers.memory import db, paths
from crewsaidarr.helpers.memory.utils import add_fact, search_facts


def _assert_posix_mode(path: Path, expected: int) -> None:
    """Assert a file/dir mode on POSIX only.

    Windows has no POSIX mode bits (``stat`` reports 0o777/0o666 whatever
    ``chmod`` asked for); file privacy there is ACL-based and out of scope,
    so the mode assertion is skipped on win32 while the rest of the test
    (the path was created, content is right) still runs.
    """
    if sys.platform != "win32":
        assert stat.S_IMODE(path.stat().st_mode) == expected


def test_memory_root_path_is_pure(tmp_path):
    root = tmp_path / "proj"
    assert paths.memory_root_path(root) == root / ".crewsaidarr"
    assert not (root / ".crewsaidarr").exists()  # pure: creates nothing


def test_memory_root_creates_0700(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    out = paths.memory_root(root)
    assert out == root / ".crewsaidarr"
    _assert_posix_mode(out, 0o700)


def test_lancedb_dir_creates_0700(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    out = paths.lancedb_dir(root)
    assert out == root / ".crewsaidarr" / "lancedb"
    _assert_posix_mode(out, 0o700)
    _assert_posix_mode(root / ".crewsaidarr", 0o700)


def test_prepare_lancedb_dir_is_0700(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    out = paths.prepare_lancedb_dir(root)
    assert out == root / ".crewsaidarr" / "lancedb"
    _assert_posix_mode(out, 0o700)


def test_private_umask_restricts_created_files(tmp_path):
    before = os.umask(0o022)
    os.umask(before)
    try:
        with paths.private_umask():
            probe = tmp_path / "probe.txt"
            probe.write_text("secret")
            _assert_posix_mode(probe, 0o600)
        # The previous umask is restored after the block.
        after = os.umask(0o022)
        os.umask(after)
        assert after == before
    finally:
        os.umask(before)


def test_private_umask_restores_on_exception(tmp_path):
    before = os.umask(0o022)
    os.umask(before)
    try:
        try:
            with paths.private_umask():
                raise RuntimeError("boom")
        except RuntimeError:
            pass
        after = os.umask(0o022)
        os.umask(after)
        assert after == before
    finally:
        os.umask(before)


def test_get_db_path_unchanged_by_refactor(tmp_path):
    root = tmp_path / "proj"
    assert db.get_db_path(root=root) == root / ".crewsaidarr" / "memory.v1" / "cache.db"
    assert db.get_db_path(root=str(root)) == root / ".crewsaidarr" / "memory.v1" / "cache.db"


def test_memory_db_files_are_private_after_refactor(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    db.init_db(root=root)
    db_path = db.get_db_path(root=root)
    assert db_path.exists()
    _assert_posix_mode(db_path, 0o600)
    _assert_posix_mode(db_path.parent, 0o700)


def test_same_named_repos_do_not_share_a_store(tmp_path):
    """Two repos named 'proj' under different parents get different
    stores, and a fact written to one is invisible in the other."""
    root_a = tmp_path / "x" / "proj"
    root_b = tmp_path / "y" / "proj"
    root_a.mkdir(parents=True)
    root_b.mkdir(parents=True)

    assert paths.memory_root(root_a) != paths.memory_root(root_b)
    assert db.get_db_path(root=root_a) != db.get_db_path(root=root_b)

    coder_a = SimpleNamespace(root=root_a)
    coder_b = SimpleNamespace(root=root_b)
    add_fact(coder_a, "the alpha repo uses the red widget")
    assert search_facts(coder_a, words=["alpha"]) != []
    assert search_facts(coder_b, words=["alpha"]) == []
    assert search_facts(coder_a, words=["widget"]) != []
    assert search_facts(coder_b, words=["widget"]) == []
