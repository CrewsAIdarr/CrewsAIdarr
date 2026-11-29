"""SQLite database schema and helpers for the Memorizer fact store.

Schema
------

Facts (id_fact INTEGER PRIMARY KEY, date TIMESTAMP, fact TEXT)
Tags  (id_tag  INTEGER PRIMARY KEY, tag TEXT UNIQUE)
FactTags (id_tag INTEGER, id_fact INTEGER, PRIMARY KEY (id_tag, id_fact))

A virtual FTS5 table (facts_fts) is kept in sync with the Facts table
for full-text search.

Multi-process safety is achieved via WAL journal mode and BEGIN IMMEDIATE
transactions.
"""

import logging
import sqlite3
import threading
from pathlib import Path

from crewsaidarr.helpers.memory.paths import memory_root_path
from crewsaidarr.helpers.secure_files import ensure_private_dir, tighten_file_mode

logger = logging.getLogger(__name__)

# Increment this when the schema changes in an incompatible way
SCHEMA_VERSION = 1

# Thread-local storage: each thread keeps one connection *per root*, so a
# process hosting coders for two projects never writes project B's facts
# into project A's database (C-M2).
_local = threading.local()

# Roots whose schema has been created in this process (per-root, not global).
_INIT_COMPLETED: set[str] = set()
_INIT_LOCK = threading.Lock()


def get_schema_version() -> int:
    """Return the current schema version."""

    return SCHEMA_VERSION


def get_db_path(root: Path | str | None = None) -> Path:
    """Return the filesystem path of the SQLite database.

    If *root* is provided (e.g. ``coder.root``), the database lives at
    ``{root}/.crewsaidarr/memory.v{SCHEMA_VERSION}/cache.db``. Otherwise
    the current working directory is used. Pure path computation — it
    does not create anything; see :func:`memory_root` in
    ``crewsaidarr.helpers.memory.paths`` for the shared path layer.
    """
    return memory_root_path(root) / f"memory.v{SCHEMA_VERSION}" / "cache.db"


def _get_connection(root: Path | None = None) -> sqlite3.Connection:
    """Return a thread-local, write-optimised SQLite connection for ``root``.

    Connections are keyed by the resolved database path: a cached
    connection for one root is never reused for another (C-M2). The
    database directory is created 0700 and the file tightened to 0600
    (C-M1) — facts may contain conversation/code context.
    """
    db_path = get_db_path(root).resolve()
    conns = getattr(_local, "conns", None)
    if conns is None:
        conns = {}
        _local.conns = conns

    conn = conns.get(str(db_path))
    if conn is None:
        ensure_private_dir(db_path.parent)

        conn = sqlite3.connect(str(db_path), timeout=10.0)
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.row_factory = sqlite3.Row

        # sqlite creates the file (and -wal/-shm) at the umask default;
        # tighten them after connect. The -wal/-shm files may not exist
        # yet on a fresh database; they inherit the directory's privacy
        # only via the 0700 parent, so re-tighten on every new connection.
        tighten_file_mode(db_path)
        for suffix in ("-wal", "-shm"):
            sibling = Path(str(db_path) + suffix)
            if sibling.exists():
                tighten_file_mode(sibling)

        conns[str(db_path)] = conn

    return conn


def init_db(root: Path | None = None) -> None:
    """Create the schema (tables, indexes, FTS) if it does not exist.

    Runs once per root per process — a second root gets its own schema
    instead of being silently skipped by a process-global gate (C-M2).
    """
    db_key = str(get_db_path(root).resolve())

    with _INIT_LOCK:
        if db_key in _INIT_COMPLETED:
            return

    conn = _get_connection(root)

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS Facts (
            id_fact INTEGER PRIMARY KEY AUTOINCREMENT,
            date    TIMESTAMP NOT NULL DEFAULT (datetime('now')),
            fact    TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS Tags (
            id_tag INTEGER PRIMARY KEY AUTOINCREMENT,
            tag    TEXT NOT NULL UNIQUE
        );

        CREATE TABLE IF NOT EXISTS FactTags (
            id_tag  INTEGER NOT NULL REFERENCES Tags(id_tag),
            id_fact INTEGER NOT NULL REFERENCES Facts(id_fact),
            PRIMARY KEY (id_tag, id_fact)
        );

        CREATE VIRTUAL TABLE IF NOT EXISTS facts_fts USING fts5(
            fact,
            content='Facts',
            content_rowid='id_fact',
            tokenize='porter unicode61'
        );

        -- Triggers to keep FTS in sync
        CREATE TRIGGER IF NOT EXISTS facts_ai AFTER INSERT ON Facts BEGIN
            INSERT INTO facts_fts(rowid, fact) VALUES (new.id_fact, new.fact);
        END;

        CREATE TRIGGER IF NOT EXISTS facts_ad AFTER DELETE ON Facts BEGIN
            INSERT INTO facts_fts(facts_fts, rowid, fact) VALUES('delete', old.id_fact, old.fact);
        END;

        CREATE TRIGGER IF NOT EXISTS facts_au AFTER UPDATE ON Facts BEGIN
            INSERT INTO facts_fts(facts_fts, rowid, fact) VALUES('delete', old.id_fact, old.fact);
            INSERT INTO facts_fts(rowid, fact) VALUES (new.id_fact, new.fact);
        END;
        """)

    conn.commit()

    with _INIT_LOCK:
        _INIT_COMPLETED.add(db_key)

    logger.debug("Memory DB initialised at %s", get_db_path(root))


def _ensure_tags(cursor: sqlite3.Cursor, tags: list[str]) -> dict[str, int]:
    """Ensure every tag in *tags* exists in the Tags table.

    Returns a mapping ``{tag_name: id_tag}`` for all requested tags.
    """

    tag_ids: dict[str, int] = {}

    for t in tags:
        cursor.execute("INSERT OR IGNORE INTO Tags (tag) VALUES (?)", (t,))
        cursor.execute("SELECT id_tag FROM Tags WHERE tag = ?", (t,))
        row = cursor.fetchone()

        if row:
            tag_ids[t] = row["id_tag"]

    return tag_ids


def _link_fact_tags(
    cursor: sqlite3.Cursor, id_fact: int, tags: list[str], tag_ids: dict[str, int]
) -> None:
    """Link *id_fact* to each tag in *tags* via the FactTags table."""

    for t in tags:
        id_tag = tag_ids.get(t)

        if id_tag is not None:
            cursor.execute(
                "INSERT OR IGNORE INTO FactTags (id_tag, id_fact) VALUES (?, ?)",
                (id_tag, id_fact),
            )
