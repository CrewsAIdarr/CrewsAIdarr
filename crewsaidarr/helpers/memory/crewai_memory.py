"""CrewAI Memory over the existing Memorizer FTS store (Phase 2, step 1).

This module is the single place where CrewAI's ``Memory`` meets
crewsaidarr's own fact store. The design is deliberately boring:

* One store, not two. The FTS ``StorageBackend`` reads and writes the
  same SQLite Memorizer database (``crewsaidarr.helpers.memory``) the
  memorizer sub-agent already uses. There is no second copy to sync, no
  migration, and no new native dependency.
* No vendor embedder. CrewAI's ``Memory`` builds a vendor-default
  embedding client on first use when the embedder key is omitted (it
  fails without a provider key), so this module always passes an
  explicit embedder: :class:`KeywordEmbedder`, a local callable that
  returns zero vectors and never touches the network. The FTS backend
  ignores embeddings entirely; keyword rank is the score.
* No LLM on the hot paths. ``remember()`` always passes scope,
  categories, and importance explicitly, and the ``Memory`` is built
  with a consolidation threshold nothing can reach, so the encoding
  flow takes its fast path and never calls the LLM. ``recall()`` runs
  at ``depth="shallow"``, which embeds (zero vectors) and searches
  without any LLM call. The configured LLM object is still constructed
  (lazily, no key or network at construction) because ``Memory``
  requires one — it is simply never invoked by this slice. Exception:
  a model string CrewAI cannot route to a native provider (e.g. the
  gateway alias ``openai/auto``) cannot be built into an instance, and
  a lazy string would raise inside ``_encode_batch`` (which resolves
  ``self._llm`` eagerly) and lose the fact — so the builder falls back
  to a never-called ``BaseLLM`` stand-in whose ``call`` raises loudly
  (see ``_noop_analysis_llm``).
* Default off. Everything here is gated on
  :func:`crewai_memory_enabled`: the ``/auto-memory`` toggle must be
  on *and* the CrewAI slice flag (``coder.crewai_memory``) must be on.
  The slice flag defaults to ``False`` and is flipped only by an
  explicit ``/auto-memory on``. ``/auto-memory off`` stops all CrewAI
  calls (the kill switch).

Query-text handoff
------------------
CrewAI's storage protocol passes only an embedding vector to
``StorageBackend.search`` — never the query text — so a keyword backend
cannot see what to search for. The embedder is the one component that
sees the text, so :class:`KeywordEmbedder` records the texts it embeds
in a :mod:`contextvars` slot, and the backend reads that slot back in
``search()``. This is sound for every flow this slice exercises:

* ``recall(depth="shallow")`` embeds the query and searches on the
  same thread, so the slot holds exactly the query.
* ``remember()`` runs the encoding flow on CrewAI's single-worker save
  pool; ``_submit_save`` copies the context into the pool, and the
  similarity search runs in that same context, so the slot holds the
  fact being saved — which is the correct similarity query.
* This module only ever calls ``remember()`` with a single item (never
  ``remember_many``), so the slot never holds a batch whose ownership
  is ambiguous. If ``search()`` is ever called with no text in the
  slot (e.g. a direct call that bypassed the embedder), it returns no
  results rather than guessing.

Record identity
---------------
CrewAI records carry UUID string ids; the Facts table carries integer
``id_fact`` keys. ``save()`` records the ``UUID -> id_fact`` mapping in
memory for the process lifetime, and ``search()``/``list_records()``
return records whose ids are ``"fts:<id_fact>"``. Both forms resolve
in ``get_record``/``update``/``delete``. Nothing is persisted for the
mapping because the Facts table has no UUID column and this slice does
not change the schema.

Import cost
----------
``crewai`` takes tens of seconds to import, so this module never
imports it at module scope. The real classes are imported lazily
inside the builders, and every builder accepts an injectable class so
tests can pass stubs. Importing this module must not import ``crewai``.
"""

from __future__ import annotations

import logging
import re
import sqlite3
import threading
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Any

from crewsaidarr.helpers.crewai_telemetry import disable_crewai_telemetry
from crewsaidarr.helpers.crewai_wiring import (
    CrewAIConfig,
    CrewAIWiringError,
    build_memory,
    crewai_config_from_args,
)
from crewsaidarr.helpers.memory.db import (
    _ensure_tags,
    _get_connection,
    _link_fact_tags,
    init_db,
)
from crewsaidarr.helpers.memory.utils import add_fact, remove_facts, search_facts

logger = logging.getLogger(__name__)

# The telemetry guard travels with the wiring: importing this module
# disables telemetry in-process, before any CrewAI import can happen.
disable_crewai_telemetry()

# Dimension of the zero vectors KeywordEmbedder returns. The value is
# arbitrary — the FTS backend ignores embeddings — but it must be
# non-zero-length and consistent so CrewAI's cosine-similarity helper
# sees a well-formed (all-zero) vector instead of an empty one.
KEYWORD_EMBEDDING_DIM = 8

# Texts most recently handed to the embedder, per context. Set by
# KeywordEmbedder.__call__, read by FTSStorageBackend.search. See the
# module docstring ("Query-text handoff") for why this exists.
_QUERY_TEXTS: ContextVar[tuple[str, ...]] = ContextVar(
    "crewsaidarr_keyword_embedder_texts", default=()
)

# Inner scope passed to Memory.remember(). It must be non-None (the
# encoding flow only takes its zero-LLM fast path when scope, categories,
# and importance are all supplied); "/" nests directly under the project
# root scope with no extra level.
_DEFAULT_INNER_SCOPE = "/"

# Consolidation threshold nothing can reach. FTS scores are mapped into
# (0, 1), so a threshold of 1.0 means the encoding flow never takes the
# consolidation branch and never calls the LLM on write. Deduplication
# stays the memorizer's job (ReplaceFacts deletes stale facts
# explicitly), exactly as it is for direct add_fact writes today.
_NO_CONSOLIDATION_THRESHOLD = 1.0

# Words are extracted from query/fact text with this pattern before they
# reach the FTS MATCH query. It strips quotes, stars, and FTS5 operators
# so a fact containing them cannot break out of the quoted-prefix terms
# search_facts builds.
_WORD_RE = re.compile(r"[A-Za-z0-9_]+")

# Recall queries are natural language ("which widget does the alpha repo
# use?"), while FTS MATCH conjunctions every term — a query word that
# appears in no fact (e.g. "which", "does") would return nothing at all.
# The backend therefore drops closed-class words before searching and
# keeps only content words. This filter applies only to the CrewAI
# backend's word extraction; the SearchFacts tool contract (explicit
# keywords) is unchanged.
_STOPWORDS = frozenset(
    {
        "a",
        "about",
        "after",
        "again",
        "all",
        "am",
        "an",
        "and",
        "any",
        "are",
        "as",
        "at",
        "be",
        "because",
        "been",
        "before",
        "being",
        "below",
        "between",
        "both",
        "but",
        "by",
        "can",
        "could",
        "did",
        "do",
        "does",
        "doing",
        "down",
        "during",
        "each",
        "few",
        "for",
        "from",
        "further",
        "had",
        "has",
        "have",
        "having",
        "he",
        "her",
        "here",
        "hers",
        "herself",
        "him",
        "himself",
        "his",
        "how",
        "i",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "itself",
        "just",
        "me",
        "more",
        "most",
        "my",
        "myself",
        "no",
        "nor",
        "not",
        "of",
        "off",
        "on",
        "once",
        "only",
        "or",
        "other",
        "our",
        "ours",
        "ourselves",
        "out",
        "over",
        "own",
        "same",
        "she",
        "should",
        "so",
        "some",
        "such",
        "than",
        "that",
        "the",
        "their",
        "theirs",
        "them",
        "themselves",
        "then",
        "there",
        "these",
        "they",
        "this",
        "those",
        "through",
        "to",
        "too",
        "under",
        "until",
        "up",
        "very",
        "was",
        "we",
        "were",
        "what",
        "when",
        "where",
        "which",
        "while",
        "who",
        "whom",
        "why",
        "will",
        "with",
        "would",
        "you",
        "your",
        "yours",
        "yourself",
        "yourselves",
    }
)


def project_root_scope(coder: Any) -> str:
    """Return the CrewAI root scope for *coder*'s project.

    ``/project/<root-dir-name>`` with anything outside
    ``[A-Za-z0-9_.-]`` replaced by ``-``. The store itself is already
    per-project (G3 paths); the scope is the second, CrewAI-side layer
    that keeps records from two same-named projects distinct inside
    CrewAI's own accounting.
    """
    root = getattr(coder, "root", None)
    name = getattr(root, "name", None) if root is not None else None
    if not name:
        name = "default"
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "-", str(name)).strip("-") or "default"
    return f"/project/{safe}"


def crewai_memory_enabled(coder: Any) -> bool:
    """Return True only when the CrewAI memory slice is switched on.

    Both conditions are required: the ``/auto-memory`` toggle
    (``coder.auto_memory``) and the slice flag (``coder.crewai_memory``,
    default ``False``). ``/auto-memory off`` therefore stops all CrewAI
    calls; a fresh coder never enables the slice by accident.
    """
    return bool(getattr(coder, "auto_memory", True) and getattr(coder, "crewai_memory", False))


class KeywordEmbedder:
    """A local, no-network embedder for the keyword backend.

    Calling it returns a zero vector per input text and records the
    texts in the :data:`_QUERY_TEXTS` context slot so the FTS backend
    can recover the query that produced a given embedding (CrewAI's
    storage protocol passes only the vector to ``search``). It never
    calls a provider, needs no key, and is deterministic.
    """

    def __init__(self, dim: int = KEYWORD_EMBEDDING_DIM) -> None:
        self.dim = dim
        self.calls: int = 0
        self.last_texts: tuple[str, ...] = ()

    def __call__(self, texts: list[str]) -> list[list[float]]:
        texts = list(texts or [])
        self.calls += 1
        self.last_texts = tuple(texts)
        _QUERY_TEXTS.set(tuple(texts))
        return [[0.0] * self.dim for _ in texts]


def _fts_score(rank: float) -> float:
    """Map an FTS5 rank to a CrewAI similarity score in (0, 1).

    FTS5 ranks are negative with smaller (more negative) meaning a
    better match, so the score must grow as the rank gets more
    negative: ``(-rank) / (1 + (-rank))``. The tempting
    ``1 / (1 + (-rank))`` inverts the order — a long, dilute document
    (rank near zero) would outscore the exact short match. Scores stay
    strictly inside (0, 1), so the consolidation threshold of 1.0 is
    never reached.
    """
    neg = -float(rank)
    if neg <= 0.0:
        return 0.0
    return neg / (1.0 + neg)


def _naive_utc(value: Any) -> datetime | None:
    """Parse *value* to a naive UTC datetime, or ``None`` if unparsable.

    The Memorizer stores ``date`` as ``datetime.now(timezone.utc).isoformat()``,
    i.e. an offset string (``+00:00``). CrewAI's ``MemoryRecord`` defaults
    to naive ``datetime.utcnow()`` and ``compute_composite_score`` subtracts
    a record's ``created_at`` from naive ``utcnow()`` — passing the stored
    string through would parse to an aware datetime and crash recall
    with ``can't subtract offset-naive and offset-aware datetimes``.
    Normalising to naive UTC matches the reference LanceDB storage,
    whose JSON round-trip drops the offset.
    """
    if value is None:
        return None
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except ValueError:
            return None
    if isinstance(value, datetime):
        if value.tzinfo is not None:
            value = value.astimezone(timezone.utc).replace(tzinfo=None)
        return value
    return None


def _noop_analysis_llm(model: str) -> Any:
    """A never-called LLM stand-in for models CrewAI cannot route.

    ``Memory._encode_batch`` resolves ``self._llm`` eagerly when the
    encoding flow is built — even on the Group A fast path, which never
    invokes it. A model string (e.g. the gateway alias ``openai/auto``)
    that CrewAI cannot route to a native provider would raise there
    (LiteLLM is not installed), and ``remember()`` would silently
    return ``None`` with the fact lost. Passing a real ``BaseLLM``
    instance instead keeps the flow intact; the instance's ``call``
    raises loudly, so any future path that actually tries LLM analysis
    fails closed instead of calling the network with the wrong model.
    """
    from crewai.llms.base_llm import BaseLLM

    class _NoopAnalysisLLM(BaseLLM):
        def call(
            self,
            messages,
            tools=None,
            callbacks=None,
            available_functions=None,
            from_task=None,
            from_agent=None,
            response_model=None,
            **kwargs,
        ):
            raise RuntimeError(
                "CrewAI memory slice: LLM analysis is disabled by design "
                f"(model {model!r} cannot be routed to a native provider "
                "and this slice never calls the LLM). If this raises, a "
                "code path attempted analysis outside the fast/shallow "
                "paths — do not silence it."
            )

    return _NoopAnalysisLLM(model=model)


def _words_from_texts(texts: Any) -> list[str]:
    """Extract clean FTS words from one or more texts.

    Tokenises with :data:`_WORD_RE` and drops stopwords (see
    :data:`_STOPWORDS`): a natural-language query carries closed-class
    words that appear in no fact, and FTS MATCH would conjunction them
    into an empty result.
    """
    words: list[str] = []
    if isinstance(texts, str):
        texts = (texts,)
    for text in texts or ():
        for word in _WORD_RE.findall(str(text)):
            lowered = word.lower()
            if lowered not in _STOPWORDS:
                words.append(word)
    return words


class FTSStorageBackend:
    """A CrewAI ``StorageBackend`` over the Memorizer FTS store.

    Implements the protocol in ``crewai.memory.storage.backend``
    (``save``/``search``/``delete``/``update``/``get_record``/
    ``list_records``/``get_scope_info``/``list_scopes``/
    ``list_categories``/``count``/``reset`` plus the ``a*`` async
    variants, which delegate to the synchronous ones). The backend owns
    exactly one scope — the project root scope — and the per-project
    SQLite database behind it.

    ``save`` maps to ``add_fact``; ``search`` maps to ``search_facts``
    with the FTS rank as the score; ``delete`` maps to ``remove_facts``.
    ``search`` ignores the embedding it is handed (the backend has no
    vectors) and searches the query text recovered from the embedder's
    context slot instead; with no text available it returns no results.
    """

    def __init__(
        self,
        coder: Any,
        root_scope: str | None = None,
        record_class: Any = None,
    ) -> None:
        self._coder = coder
        self._root_scope = root_scope or project_root_scope(coder)
        # Record class for results; defaults to the real
        # ``crewai.memory.types.MemoryRecord`` (imported lazily).
        # Injectable so backend tests can run without crewai installed.
        self._record_class = record_class
        # MemoryRecord UUID -> id_fact for records saved in this process.
        self._id_map: dict[str, int] = {}
        self._closed = False
        # One lock serialises save/delete/update against the shared
        # SQLite connection; the db layer itself is thread-local, so
        # this only guards the in-memory id map.
        self._lock = threading.Lock()

    # -- scope helpers -------------------------------------------------

    @property
    def root_scope(self) -> str:
        return self._root_scope

    def _scope_matches(self, scope_prefix: str | None) -> bool:
        """True when *scope_prefix* covers this backend's one scope."""
        if scope_prefix is None:
            return True
        prefix = str(scope_prefix).rstrip("/") or "/"
        if prefix == "/":
            return True
        root = self._root_scope.rstrip("/") or "/"
        return root == prefix or root.startswith(prefix + "/")

    # -- record identity -----------------------------------------------

    @staticmethod
    def _record_id_for_fact(id_fact: int) -> str:
        return f"fts:{id_fact}"

    def _resolve_id_fact(self, record_id: str) -> int | None:
        """Map a record id back to its integer ``id_fact``.

        Accepts the in-process UUIDs recorded by :meth:`save` and the
        ``fts:<id>`` ids returned by :meth:`search`/:meth:`list_records`.
        Returns ``None`` when the id cannot be resolved.
        """
        with self._lock:
            if record_id in self._id_map:
                return self._id_map[record_id]
        if isinstance(record_id, str) and record_id.startswith("fts:"):
            try:
                return int(record_id[4:])
            except ValueError:
                return None
        return None

    def id_fact_for(self, record_id: str) -> int | None:
        """Return the ``id_fact`` for a record id, or ``None``."""
        return self._resolve_id_fact(record_id)

    # -- record construction -------------------------------------------

    def _to_memory_record(self, row: dict[str, Any], record_class: Any = None):
        """Build a CrewAI record from a fact row.

        ``record_class`` is injectable for tests; defaults to the
        class passed to the constructor, else the real
        ``crewai.memory.types.MemoryRecord`` (imported lazily).
        """
        record_class = record_class or self._record_class
        if record_class is None:
            from crewai.memory.types import MemoryRecord as record_class

        record_kwargs: dict[str, Any] = {
            "id": self._record_id_for_fact(int(row["id_fact"])),
            "content": str(row["fact"]),
            "scope": self._root_scope,
            "categories": list(row.get("tags") or []),
            "metadata": {"id_fact": int(row["id_fact"])},
            "importance": 0.5,
            "source": "memorizer",
        }
        created_at = _naive_utc(row.get("date"))
        if created_at is not None:
            record_kwargs["created_at"] = created_at
        return record_class(**record_kwargs)

    # -- StorageBackend: write -----------------------------------------

    def save(self, records: list[Any]) -> None:
        """Persist records as facts (``save`` -> ``add_fact``)."""
        for record in records or []:
            content = str(getattr(record, "content", "") or "")
            if not content.strip():
                continue
            categories = list(getattr(record, "categories", None) or [])
            id_fact = add_fact(self._coder, fact=content, tags=categories)
            with self._lock:
                self._id_map[str(getattr(record, "id", ""))] = int(id_fact)

    async def asave(self, records: list[Any]) -> None:
        self.save(records)

    # -- StorageBackend: read ------------------------------------------

    def search(
        self,
        query_embedding: list[float],
        scope_prefix: str | None = None,
        categories: list[str] | None = None,
        metadata_filter: dict[str, Any] | None = None,
        limit: int = 10,
        min_score: float = 0.0,
    ) -> list[tuple[Any, float]]:
        """Keyword search (``search`` -> ``search_facts``).

        The embedding is ignored — the query text is recovered from the
        embedder's context slot (see the module docstring). With no
        query text, or a scope prefix outside this backend's scope,
        returns no results.
        """
        if not self._scope_matches(scope_prefix):
            return []
        words = _words_from_texts(_QUERY_TEXTS.get())
        if not words:
            return []
        results = search_facts(
            self._coder,
            words=words,
            tags=list(categories) if categories else None,
            limit=int(limit),
        )
        scored: list[tuple[Any, float]] = []
        for row in results:
            score = _fts_score(float(row.get("rank", 0.0) or 0.0))
            if score < float(min_score or 0.0):
                continue
            scored.append((self._to_memory_record(row), score))
        return scored

    async def asearch(
        self,
        query_embedding: list[float],
        scope_prefix: str | None = None,
        categories: list[str] | None = None,
        metadata_filter: dict[str, Any] | None = None,
        limit: int = 10,
        min_score: float = 0.0,
    ) -> list[tuple[Any, float]]:
        return self.search(
            query_embedding,
            scope_prefix=scope_prefix,
            categories=categories,
            metadata_filter=metadata_filter,
            limit=limit,
            min_score=min_score,
        )

    def get_record(self, record_id: str) -> Any | None:
        """Return one record by id, or ``None`` if it cannot be found."""
        id_fact = self._resolve_id_fact(record_id)
        if id_fact is None:
            return None
        init_db(root=self._coder.root)
        conn = _get_connection(root=self._coder.root)
        row = conn.execute(
            "SELECT id_fact, fact, date FROM Facts WHERE id_fact = ?",
            (id_fact,),
        ).fetchone()
        if row is None:
            return None
        tags = conn.execute(
            """
            SELECT t.tag FROM Tags t
            JOIN FactTags ft ON ft.id_tag = t.id_tag
            WHERE ft.id_fact = ?
            """,
            (id_fact,),
        ).fetchall()
        return self._to_memory_record(
            {
                "id_fact": row["id_fact"],
                "fact": row["fact"],
                "date": row["date"],
                "tags": [r["tag"] for r in tags],
            }
        )

    def list_records(
        self,
        scope_prefix: str | None = None,
        limit: int = 200,
        offset: int = 0,
    ) -> list[Any]:
        """List records in scope, newest first."""
        if not self._scope_matches(scope_prefix):
            return []
        init_db(root=self._coder.root)
        conn = _get_connection(root=self._coder.root)
        rows = conn.execute(
            """
            SELECT f.id_fact, f.fact, f.date,
                   GROUP_CONCAT(t.tag, ',') AS tags
            FROM Facts f
            LEFT JOIN FactTags ft ON ft.id_fact = f.id_fact
            LEFT JOIN Tags t ON t.id_tag = ft.id_tag
            GROUP BY f.id_fact
            ORDER BY f.id_fact DESC
            LIMIT ? OFFSET ?
            """,
            (int(limit), int(offset)),
        ).fetchall()
        records = []
        for row in rows:
            tag_list = row["tags"].split(",") if row["tags"] else []
            records.append(
                self._to_memory_record(
                    {
                        "id_fact": row["id_fact"],
                        "fact": row["fact"],
                        "date": row["date"],
                        "tags": tag_list,
                    }
                )
            )
        return records

    def get_scope_info(self, scope: str) -> Any:
        """Return scope info for this backend's one scope."""
        from crewai.memory.types import ScopeInfo

        init_db(root=self._coder.root)
        conn = _get_connection(root=self._coder.root)
        count = conn.execute("SELECT COUNT(*) AS n FROM Facts").fetchone()["n"]
        dates = conn.execute(
            "SELECT MIN(date) AS oldest, MAX(date) AS newest FROM Facts"
        ).fetchone()
        cats = self.list_categories()
        oldest = dates["oldest"]
        newest = dates["newest"]
        return ScopeInfo(
            path=scope,
            record_count=int(count),
            categories=sorted(cats),
            oldest_record=oldest,
            newest_record=newest,
            child_scopes=[],
        )

    def list_scopes(self, parent: str = "/") -> list[str]:
        """This backend owns exactly one scope."""
        if not self._scope_matches(parent if parent != "/" else None):
            return []
        return [self._root_scope]

    def list_categories(self, scope_prefix: str | None = None) -> dict[str, int]:
        """Tag -> fact count within scope."""
        if not self._scope_matches(scope_prefix):
            return {}
        init_db(root=self._coder.root)
        conn = _get_connection(root=self._coder.root)
        rows = conn.execute("""
            SELECT t.tag AS tag, COUNT(*) AS n
            FROM Tags t
            JOIN FactTags ft ON ft.id_tag = t.id_tag
            GROUP BY t.tag
            """).fetchall()
        return {row["tag"]: int(row["n"]) for row in rows}

    def count(self, scope_prefix: str | None = None) -> int:
        """Count records in scope."""
        if not self._scope_matches(scope_prefix):
            return 0
        init_db(root=self._coder.root)
        conn = _get_connection(root=self._coder.root)
        return int(conn.execute("SELECT COUNT(*) AS n FROM Facts").fetchone()["n"])

    # -- StorageBackend: delete / update -------------------------------

    def delete(
        self,
        scope_prefix: str | None = None,
        categories: list[str] | None = None,
        record_ids: list[str] | None = None,
        older_than: datetime | None = None,
        metadata_filter: dict[str, Any] | None = None,
    ) -> int:
        """Delete matching records (``delete`` -> ``remove_facts``).

        With explicit ``record_ids`` those records are removed. With
        only a scope/categories filter, the matching records are listed
        first and then removed. With no criteria at all nothing is
        deleted (fail-closed; :meth:`reset` is the explicit delete-all).
        """
        if not self._scope_matches(scope_prefix):
            return 0
        has_criteria = bool(
            record_ids
            or categories
            or older_than is not None
            or metadata_filter
            or scope_prefix is not None
        )
        if not has_criteria:
            # No criteria at all: delete nothing (fail-closed; reset()
            # is the explicit delete-all). Without this guard the
            # list-and-delete branch below would remove the whole scope.
            return 0
        id_facts: list[int] = []
        if record_ids:
            for record_id in record_ids:
                resolved = self._resolve_id_fact(str(record_id))
                if resolved is not None:
                    id_facts.append(resolved)
        else:
            for record in self.list_records(scope_prefix=scope_prefix, limit=100000):
                if categories and not set(categories) & set(record.categories):
                    continue
                if metadata_filter and not all(
                    record.metadata.get(key) == value for key, value in metadata_filter.items()
                ):
                    continue
                resolved = self._resolve_id_fact(str(record.id))
                if resolved is not None:
                    id_facts.append(resolved)
            if older_than is not None:
                kept = []
                for id_fact in id_facts:
                    rec = self.get_record(self._record_id_for_fact(id_fact))
                    if rec is not None and rec.created_at >= older_than:
                        continue
                    kept.append(id_fact)
                id_facts = kept
        if not id_facts:
            return 0
        deleted = remove_facts(self._coder, id_facts=id_facts)
        with self._lock:
            for record_id, id_fact in list(self._id_map.items()):
                if id_fact in set(id_facts):
                    del self._id_map[record_id]
        return int(deleted)

    async def adelete(
        self,
        scope_prefix: str | None = None,
        categories: list[str] | None = None,
        record_ids: list[str] | None = None,
        older_than: datetime | None = None,
        metadata_filter: dict[str, Any] | None = None,
    ) -> int:
        return self.delete(
            scope_prefix=scope_prefix,
            categories=categories,
            record_ids=record_ids,
            older_than=older_than,
            metadata_filter=metadata_filter,
        )

    def update(self, record: Any) -> None:
        """Replace the stored text/tags of an existing record."""
        id_fact = self._resolve_id_fact(str(getattr(record, "id", "")))
        if id_fact is None:
            raise ValueError(
                f"Cannot update record {getattr(record, 'id', None)!r}: "
                "unknown id (records are addressable by their save-time "
                "UUID or their 'fts:<id_fact>' id)."
            )
        init_db(root=self._coder.root)
        conn = _get_connection(root=self._coder.root)
        cursor = conn.cursor()
        try:
            cursor.execute("BEGIN IMMEDIATE")
            cursor.execute(
                "UPDATE Facts SET fact = ? WHERE id_fact = ?",
                (str(getattr(record, "content", "") or ""), id_fact),
            )
            if cursor.rowcount == 0:
                raise ValueError(f"No fact with id_fact={id_fact}")
            cursor.execute("DELETE FROM FactTags WHERE id_fact = ?", (id_fact,))
            categories = list(getattr(record, "categories", None) or [])
            if categories:
                tag_ids = _ensure_tags(cursor, categories)
                _link_fact_tags(cursor, id_fact, categories, tag_ids)
            conn.commit()
        except sqlite3.OperationalError:
            conn.rollback()
            raise

    def reset(self, scope_prefix: str | None = None) -> None:
        """Delete all records in scope (explicit delete-all)."""
        if not self._scope_matches(scope_prefix):
            return
        records = self.list_records(scope_prefix=scope_prefix, limit=100000)
        id_facts = [
            resolved
            for record in records
            if (resolved := self._resolve_id_fact(str(record.id))) is not None
        ]
        if id_facts:
            remove_facts(self._coder, id_facts=id_facts)
        with self._lock:
            self._id_map.clear()

    def close(self) -> None:
        """Release backend state.

        Saves are synchronous SQLite commits, so there is nothing to
        flush; this clears the in-process id map and marks the backend
        closed. ``Memory.close()`` probes for this method and calls it.
        """
        with self._lock:
            self._id_map.clear()
        self._closed = True


# -- Memory construction ------------------------------------------------


def _crewai_config_for_coder(coder: Any) -> CrewAIConfig:
    """Build the G2 config for *coder*'s configured model.

    Prefers the coder's parsed args (the same source ``main_async``
    resolved the model from); falls back to the active model object
    when the coder carries no args (tests, sub-agents built by hand).
    Raises :class:`CrewAIWiringError` when no model string is available.
    """
    args = getattr(coder, "args", None)
    if args is not None:
        return crewai_config_from_args(args)
    model = None
    get_active = getattr(coder, "get_active_model", None)
    if callable(get_active):
        model = get_active()
    model_name = getattr(model, "name", None) if model is not None else None
    if not isinstance(model_name, str) or not model_name.strip():
        raise CrewAIWiringError(
            "Cannot build a CrewAI config: the coder has no args and no "
            "active model with a name."
        )
    return CrewAIConfig(model=model_name)


def build_crewai_memory(
    coder: Any,
    memory_class: Any = None,
    llm_class: Any = None,
    storage_class: Any = None,
    embedder: Any = None,
) -> Any:
    """Build a CrewAI ``Memory`` over *coder*'s FTS store.

    The LLM comes from the G2 wiring (the user's configured model, no
    vendor default); the storage is a fresh :class:`FTSStorageBackend`
    for this coder's root; the embedder is a :class:`KeywordEmbedder`
    unless the caller supplies one (never the vendor default — the
    embedder key is always passed explicitly). The memory is rooted at
    the project scope and never consolidates via the LLM. Importing
    ``crewai`` happens here, lazily, not at module import.

    If the configured model string cannot be routed to a native CrewAI
    provider (e.g. the gateway alias ``openai/auto``), the LLM is a
    never-called ``BaseLLM`` stand-in instead of a built instance (see
    ``_noop_analysis_llm``) — this slice never calls the LLM.
    """
    config = _crewai_config_for_coder(coder)
    root_scope = project_root_scope(coder)
    storage = (storage_class or FTSStorageBackend)(coder, root_scope)
    embedder = embedder if embedder is not None else KeywordEmbedder()
    try:
        return build_memory(
            config,
            storage,
            memory_class=memory_class,
            llm_class=llm_class,
            embedder_instance=embedder,
            root_scope=root_scope,
            consolidation_threshold=_NO_CONSOLIDATION_THRESHOLD,
        )
    except Exception:
        # The configured model string may not route to a native CrewAI
        # provider — e.g. the gateway alias ``openai/auto`` (a valid
        # crewsaidarr model) is not a known OpenAI model name, so the
        # LLM factory falls back to LiteLLM, which is not installed.
        # A lazy model STRING is not a fix: _encode_batch resolves
        # self._llm eagerly and remember() would raise (fact lost).
        # Instead pass a never-called BaseLLM stand-in: the encoding
        # flow builds, the Group A fast path never invokes it, and any
        # future path that tries analysis fails loudly.
        logger.debug(
            "CrewAI LLM instance could not be built for model %r; "
            "using a never-called stand-in LLM",
            config.model,
            exc_info=True,
        )
        if memory_class is None:
            from crewai import Memory as memory_class
        return memory_class(
            storage=storage,
            llm=_noop_analysis_llm(config.model),
            embedder=embedder,
            root_scope=root_scope,
            consolidation_threshold=_NO_CONSOLIDATION_THRESHOLD,
        )


def get_fts_backend(coder: Any) -> FTSStorageBackend:
    """Return the FTS backend for *coder* (no Memory, no LLM).

    Used by paths that only need the store (e.g. deletes), so they do
    not pay the ``Memory`` construction cost.
    """
    memory = _cached_memory(coder)
    if memory is not None:
        return memory._storage  # noqa: SLF001 — same-module cache access
    return FTSStorageBackend(coder, project_root_scope(coder))


def _cached_memory(coder: Any) -> Any | None:
    """Return the Memory cached on *coder*, if any."""
    return getattr(coder, "_crewai_memory_instance", None)


def _set_cached_memory(coder: Any, memory: Any | None) -> None:
    try:
        coder._crewai_memory_instance = memory  # noqa: SLF001 — private cache slot
    except Exception:
        logger.debug("Could not cache CrewAI Memory on coder", exc_info=True)


def get_crewai_memory(coder: Any, **build_kwargs: Any) -> Any | None:
    """Return *coder*'s CrewAI ``Memory``, building and caching it once.

    Returns ``None`` when the slice is disabled (the kill switch) or
    when no model configuration can be built. A failure to build is
    logged and degrades to ``None`` — the caller falls back to the
    direct FTS helpers — rather than breaking the run.
    """
    if not crewai_memory_enabled(coder):
        return None
    cached = _cached_memory(coder)
    if cached is not None:
        return cached
    try:
        memory = build_crewai_memory(coder, **build_kwargs)
    except Exception:
        logger.debug("CrewAI Memory could not be built; disabling slice", exc_info=True)
        return None
    _set_cached_memory(coder, memory)
    return memory


# -- remember / recall ---------------------------------------------------


def remember(
    coder: Any,
    fact: str,
    tags: list[str] | None = None,
    importance: float = 0.5,
) -> int | None:
    """Store *fact* through CrewAI's ``Memory.remember()``.

    Scope, categories, and importance are all supplied explicitly, so
    the encoding flow takes its zero-LLM fast path. Returns the new
    fact's ``id_fact`` (looked up through the backend's id map), or
    ``None`` when the slice is disabled or the save fails.
    """
    memory = get_crewai_memory(coder)
    if memory is None:
        return None
    try:
        record = memory.remember(
            content=fact,
            scope=_DEFAULT_INNER_SCOPE,
            categories=list(tags or []),
            importance=float(importance),
            root_scope=project_root_scope(coder),
        )
    except Exception:
        logger.debug("CrewAI remember() failed", exc_info=True)
        return None
    if record is None:
        return None
    backend = _cached_backend(coder, memory)
    if backend is not None:
        return backend.id_fact_for(str(getattr(record, "id", "")))
    return None


def _cached_backend(coder: Any, memory: Any) -> FTSStorageBackend | None:
    storage = getattr(memory, "_storage", None)
    if isinstance(storage, FTSStorageBackend):
        return storage
    storage_attr = getattr(memory, "storage", None)
    if isinstance(storage_attr, FTSStorageBackend):
        return storage_attr
    return None


def recall_matches(
    coder: Any,
    query: str,
    depth: str = "shallow",
    limit: int = 5,
    categories: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Recall facts through CrewAI's ``Memory.recall()`` as structured rows.

    Returns the same ``id_fact``/``fact``/``date``/``tags`` shape as
    ``search_facts`` (plus the CrewAI ``score``), unmarked: the
    ``SearchFacts`` tool-result pipeline applies the A-H6 wrap before
    the rows enter context. Returns ``[]`` when the slice is disabled,
    the query is empty, or nothing matches.
    """
    memory = get_crewai_memory(coder)
    if memory is None or not query or not query.strip():
        return []
    try:
        matches = memory.recall(query, depth=depth, limit=int(limit), categories=categories)
    except Exception:
        logger.debug("CrewAI recall() failed", exc_info=True)
        return []
    rows: list[dict[str, Any]] = []
    for match in matches or []:
        record = getattr(match, "record", match)
        id_fact = None
        record_id = str(getattr(record, "id", "") or "")
        if record_id.startswith("fts:"):
            try:
                id_fact = int(record_id[4:])
            except ValueError:
                id_fact = None
        created = getattr(record, "created_at", None)
        # Same shape as search_facts: the date is an ISO string, not a
        # datetime — the tool-result pipeline JSON-serializes the rows.
        date = created.isoformat() if isinstance(created, datetime) else created
        rows.append(
            {
                "id_fact": id_fact,
                "fact": str(getattr(record, "content", "") or ""),
                "date": date,
                "tags": list(getattr(record, "categories", None) or []),
                "score": float(getattr(match, "score", 0.0) or 0.0),
            }
        )
    return rows


def recall_text(
    coder: Any,
    query: str,
    depth: str = "shallow",
    limit: int = 5,
) -> str:
    """Recall facts as one A-H6-marked text block for direct injection.

    Used where recalled text enters context without passing through the
    tool-result pipeline (e.g. the ``format_messages`` injection step).
    Returns ``""`` when there is nothing to inject.
    """
    from crewsaidarr.helpers.conversation.wrapper import mark_untrusted_content

    rows = recall_matches(coder, query, depth=depth, limit=limit)
    if not rows:
        return ""
    lines = []
    for row in rows:
        tags = ", ".join(row["tags"]) if row["tags"] else "untagged"
        lines.append(f"- {row['fact']} (tags: {tags})")
    block = "## Recalled facts\n\n" + "\n".join(lines)
    return mark_untrusted_content(block, source="memory:searchfacts")


def close_crewai_memory(coder: Any) -> None:
    """Drain and close *coder*'s CrewAI Memory, if one was built.

    Drains the background save pool (so trailing saves are not lost),
    closes the storage backend, and shuts the pool down. Never raises:
    shutdown paths must not fail the exit.
    """
    memory = _cached_memory(coder)
    if memory is None:
        return
    _set_cached_memory(coder, None)
    try:
        close = getattr(memory, "close", None)
        if callable(close):
            close()
    except Exception:
        logger.debug("CrewAI Memory close() failed", exc_info=True)
