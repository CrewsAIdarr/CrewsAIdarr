"""Tests for the CrewAI Memory over FTS slice (Phase 2, step 1).

Covers: the keyword embedder (zero vectors, no network, no key), the
project root scope, the default-off gate, the FTS StorageBackend
mapping (save/search/delete/list/update/get/count/reset/scopes/
categories — embedding ignored), the Memory construction kwargs, the
remember/recall wiring (A-H6 marking, toggle off = zero CrewAI calls),
the vendor-default embedder trap (embedder omitted fails without a
provider key; the explicit keyword embedder works offline), telemetry
still off through the new path, and 0600/0700 modes on everything the
slice creates.

Backend tests use a stub record class so they run without crewai
installed; the real-Memory tests skip unless crewai imports.
"""

import json
import os
import stat
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from crewsaidarr.helpers.memory import crewai_memory as cm
from crewsaidarr.helpers.memory.crewai_memory import (
    FTSStorageBackend,
    KeywordEmbedder,
    _QUERY_TEXTS,
    _fts_score,
    crewai_memory_enabled,
    project_root_scope,
)
from crewsaidarr.helpers.memory.utils import add_fact, search_facts

pytest.importorskip("crewai", reason="Phase 2 needs the pinned crewai dep")

# ---------------------------------------------------------------------------
# Small fakes
# ---------------------------------------------------------------------------


class StubRecord:
    """Stand-in for crewai.memory.types.MemoryRecord (backend tests)."""

    def __init__(self, **kwargs):
        self.id = kwargs.get("id", "stub-id")
        self.content = kwargs.get("content", "")
        self.scope = kwargs.get("scope", "/")
        self.categories = list(kwargs.get("categories") or [])
        self.metadata = dict(kwargs.get("metadata") or {})
        self.importance = kwargs.get("importance", 0.5)
        created = kwargs.get("created_at")
        if isinstance(created, str):
            try:
                created = datetime.fromisoformat(created)
            except ValueError:
                created = datetime.now(timezone.utc)
        self.created_at = created or datetime.now(timezone.utc)
        self.last_accessed = kwargs.get("last_accessed", self.created_at)
        self.embedding = kwargs.get("embedding")
        self.source = kwargs.get("source")
        self.private = bool(kwargs.get("private", False))


class StubLLM:
    def __init__(self, **kwargs):
        self.kwargs = kwargs


class StubMemory:
    """Recording stand-in for crewai.Memory."""

    instances = []

    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.remember_calls = []
        self.recall_calls = []
        self.close_calls = 0
        self.drain_calls = 0
        # Mirror the real Memory's storage surface: _cached_backend
        # resolves the backend from memory._storage / memory.storage.
        self.storage = kwargs.get("storage")
        self._storage = kwargs.get("storage")
        type(self).instances.append(self)

    def remember(self, content, scope=None, categories=None, importance=None,
                 root_scope=None, **kwargs):
        self.remember_calls.append(
            {
                "content": content,
                "scope": scope,
                "categories": categories,
                "importance": importance,
                "root_scope": root_scope,
            }
        )
        record = StubRecord(id="stub-uuid-1", content=content,
                            categories=list(categories or []))
        # Persist through the storage the builder wired in, like the
        # real Memory does — otherwise remember() would never land a
        # fact and tests asserting on the shared table would see nothing.
        storage = self.kwargs.get("storage")
        if storage is not None and hasattr(storage, "save"):
            storage.save([record])
        return record

    def recall(self, query, depth="deep", limit=10, categories=None, **kwargs):
        self.recall_calls.append(
            {"query": query, "depth": depth, "limit": limit,
             "categories": categories}
        )
        return []

    def drain_writes(self):
        self.drain_calls += 1

    def close(self):
        self.close_calls += 1
        self.drain_writes()


@pytest.fixture(autouse=True)
def _reset_stub_memory_instances():
    StubMemory.instances.clear()
    yield
    StubMemory.instances.clear()


def _assert_posix_mode(path: Path, expected: int) -> None:
    """Assert a file/dir mode on POSIX only (see test_memory_paths)."""
    if sys.platform != "win32":
        assert stat.S_IMODE(path.stat().st_mode) == expected


def _coder(root, **flags):
    """A minimal coder stand-in: root + toggle flags + optional args."""
    coder = SimpleNamespace(root=Path(root), auto_memory=True,
                            crewai_memory=False)
    for key, value in flags.items():
        setattr(coder, key, value)
    return coder


def _enabled_coder(root):
    """A coder with the CrewAI slice switched on."""
    args = SimpleNamespace(model="gpt-3.5-turbo",
                           openai_api_base=None, openai_api_key=None)
    return _coder(root, auto_memory=True, crewai_memory=True, args=args)


def _backend(root, **kwargs):
    coder = _coder(root)
    return FTSStorageBackend(coder, record_class=StubRecord, **kwargs)


# ---------------------------------------------------------------------------
# KeywordEmbedder
# ---------------------------------------------------------------------------


class TestKeywordEmbedder:
    def test_returns_zero_vectors_and_records_texts(self):
        embedder = KeywordEmbedder()
        out = embedder(["hello world", "second fact"])
        assert out == [[0.0] * 8, [0.0] * 8]
        assert embedder.last_texts == ("hello world", "second fact")
        assert _QUERY_TEXTS.get() == ("hello world", "second fact")

    def test_needs_no_key_and_no_network(self, monkeypatch):
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        embedder = KeywordEmbedder()
        assert embedder(["anything"]) == [[0.0] * 8]

    def test_dim_is_configurable(self):
        assert KeywordEmbedder(dim=4)(["x"]) == [[0.0] * 4]


# ---------------------------------------------------------------------------
# Scope + gate
# ---------------------------------------------------------------------------


class TestProjectRootScope:
    def test_uses_root_dir_name(self, tmp_path):
        assert project_root_scope(_coder(tmp_path / "myproj")) == "/project/myproj"

    def test_sanitises_unsafe_characters(self, tmp_path):
        assert project_root_scope(_coder(tmp_path / "my proj!")) == "/project/my-proj"

    def test_missing_root_falls_back_to_default(self):
        assert project_root_scope(SimpleNamespace()) == "/project/default"


class TestCrewaiMemoryEnabled:
    def test_default_off(self, tmp_path):
        assert not crewai_memory_enabled(_coder(tmp_path))

    def test_on_requires_both_flags(self, tmp_path):
        coder = _coder(tmp_path, auto_memory=True, crewai_memory=True)
        assert crewai_memory_enabled(coder)
        coder.auto_memory = False
        assert not crewai_memory_enabled(coder)
        coder.auto_memory = True
        coder.crewai_memory = False
        assert not crewai_memory_enabled(coder)

    def test_missing_flags_default_to_off(self, tmp_path):
        assert not crewai_memory_enabled(SimpleNamespace(root=tmp_path))


# ---------------------------------------------------------------------------
# FTS score mapping
# ---------------------------------------------------------------------------


class TestFtsScore:
    def test_better_rank_scores_higher(self):
        # More negative rank = better match = higher score.
        assert _fts_score(-10.0) > _fts_score(-1.0) > _fts_score(-0.1)

    def test_scores_stay_inside_unit_interval(self):
        for rank in (-0.01, -0.5, -1.0, -5.0, -100.0):
            score = _fts_score(rank)
            assert 0.0 < score < 1.0

    def test_zero_or_positive_rank_scores_zero(self):
        assert _fts_score(0.0) == 0.0
        assert _fts_score(1.0) == 0.0


# ---------------------------------------------------------------------------
# FTSStorageBackend (stub records — no crewai needed beyond the import)
# ---------------------------------------------------------------------------


class TestFTSStorageBackend:
    def test_save_persists_fact_and_maps_id(self, tmp_path):
        backend = _backend(tmp_path)
        record = StubRecord(id="uuid-1", content="the alpha widget is red",
                            categories=["prefs"])
        backend.save([record])
        assert backend.id_fact_for("uuid-1") == 1
        rows = search_facts(backend._coder, words=["alpha"])
        assert len(rows) == 1
        assert rows[0]["fact"] == "the alpha widget is red"

    def test_save_skips_empty_content(self, tmp_path):
        backend = _backend(tmp_path)
        backend.save([StubRecord(id="uuid-1", content="   ")])
        assert backend.count() == 0

    def test_search_uses_keyword_rank_and_ignores_embedding(self, tmp_path):
        backend = _backend(tmp_path)
        coder = backend._coder
        add_fact(coder, "the alpha repo uses the red widget", tags=["a"])
        add_fact(coder, "the beta repo uses the blue widget", tags=["b"])
        add_fact(coder, "unrelated cooking notes", tags=["c"])
        embedder = KeywordEmbedder()
        embedder(["red widget alpha"])
        # A garbage embedding must not change the result: the backend
        # searches keywords, never vectors.
        results = backend.search([9.9, -3.1, 0.0], limit=10)
        assert [r.content for r, _ in results] == [
            "the alpha repo uses the red widget"
        ]
        record, score = results[0]
        assert record.id == "fts:1"
        assert record.scope == backend.root_scope
        assert 0.0 < score < 1.0

    def test_record_created_at_is_naive_utc(self, tmp_path):
        """Stored dates carry +00:00; CrewAI scores against naive utcnow().

        The Memorizer stores ISO dates with a UTC offset. Passing one
        through to MemoryRecord would parse to an aware datetime and
        crash recall in compute_composite_score (naive - aware).
        """
        pytest.importorskip("crewai")
        from crewai.memory.types import MemoryRecord

        coder = _coder(tmp_path)
        add_fact(coder, "the zeta widget is teal", tags=["widget"])
        backend = FTSStorageBackend(coder)
        KeywordEmbedder()(["zeta widget"])
        (record, _) = backend.search([0.0] * 8, limit=5)[0]
        assert isinstance(record, MemoryRecord)
        assert record.created_at.tzinfo is None

    def test_search_with_no_query_text_returns_nothing(self, tmp_path):
        backend = _backend(tmp_path)
        add_fact(backend._coder, "the alpha widget is red")
        _QUERY_TEXTS.set(())
        assert backend.search([0.0] * 8) == []

    def test_search_respects_scope_prefix(self, tmp_path):
        backend = _backend(tmp_path)
        add_fact(backend._coder, "the alpha widget is red")
        embedder = KeywordEmbedder()
        embedder(["alpha widget"])
        assert backend.search([0.0] * 8, scope_prefix="/other/project") == []
        assert len(backend.search([0.0] * 8, scope_prefix="/project")) == 1

    def test_search_respects_categories_and_min_score(self, tmp_path):
        backend = _backend(tmp_path)
        coder = backend._coder
        add_fact(coder, "the alpha widget is red", tags=["red"])
        add_fact(coder, "the alpha widget is blue", tags=["blue"])
        add_fact(coder, "alpha widget " + "filler " * 20, tags=["long"])
        embedder = KeywordEmbedder()
        embedder(["alpha widget"])
        assert len(backend.search([0.0] * 8, categories=["red"])) == 1
        all_results = backend.search([0.0] * 8)
        assert len(all_results) == 3
        scores = [score for _, score in all_results]
        # Best first; the long document ranks below the short ones.
        # (The two short facts tie: same terms, same length.)
        assert scores[0] >= scores[1] > scores[2]
        mid = (scores[1] + scores[2]) / 2
        kept = backend.search([0.0] * 8, min_score=mid)
        assert len(kept) == 2
        assert all("filler" not in row.content for row, _ in kept)
        # Above the best score, nothing matches.
        assert backend.search([0.0] * 8, min_score=max(scores) + 0.001) == []

    def test_get_record_update_delete_round_trip(self, tmp_path):
        backend = _backend(tmp_path)
        backend.save([StubRecord(id="uuid-9", content="original fact",
                                 categories=["old"])])
        record = backend.get_record("uuid-9")
        assert record is not None
        assert record.content == "original fact"
        assert record.categories == ["old"]
        record.content = "updated fact"
        record.categories = ["new"]
        backend.update(record)
        assert backend.get_record("uuid-9").content == "updated fact"
        assert backend.get_record("uuid-9").categories == ["new"]
        assert backend.delete(record_ids=["uuid-9"]) == 1
        assert backend.get_record("uuid-9") is None
        assert backend.count() == 0

    def test_delete_with_no_criteria_deletes_nothing(self, tmp_path):
        backend = _backend(tmp_path)
        add_fact(backend._coder, "the alpha widget is red")
        assert backend.delete() == 0
        assert backend.count() == 1

    def test_update_unknown_id_raises(self, tmp_path):
        backend = _backend(tmp_path)
        with pytest.raises(ValueError, match="unknown id"):
            backend.update(StubRecord(id="nope", content="x"))

    def test_list_records_newest_first_with_pagination(self, tmp_path):
        backend = _backend(tmp_path)
        for i in range(3):
            add_fact(backend._coder, f"fact number {i}")
        rows = backend.list_records(limit=2)
        assert [r.content for r in rows] == ["fact number 2", "fact number 1"]
        assert [r.content for r in backend.list_records(limit=2, offset=2)] == [
            "fact number 0"
        ]

    def test_list_scopes_categories_count(self, tmp_path):
        backend = _backend(tmp_path)
        coder = backend._coder
        add_fact(coder, "fact one", tags=["a", "b"])
        add_fact(coder, "fact two", tags=["a"])
        assert backend.list_scopes("/") == [backend.root_scope]
        assert backend.list_scopes("/other") == []
        assert backend.list_categories() == {"a": 2, "b": 1}
        assert backend.count() == 2
        info = backend.get_scope_info(backend.root_scope)
        assert info.record_count == 2
        assert sorted(info.categories) == ["a", "b"]

    def test_reset_deletes_everything_in_scope(self, tmp_path):
        backend = _backend(tmp_path)
        add_fact(backend._coder, "fact one")
        add_fact(backend._coder, "fact two")
        backend.reset()
        assert backend.count() == 0
        assert backend.list_records() == []

    def test_close_clears_id_map(self, tmp_path):
        backend = _backend(tmp_path)
        backend.save([StubRecord(id="uuid-1", content="a fact")])
        assert backend.id_fact_for("uuid-1") == 1
        backend.close()
        assert backend.id_fact_for("uuid-1") is None
        assert backend._closed

    def test_async_variants_delegate_to_sync(self, tmp_path):
        import asyncio

        backend = _backend(tmp_path)
        asyncio.run(backend.asave([StubRecord(id="uuid-1", content="async fact")]))
        assert backend.count() == 1
        embedder = KeywordEmbedder()
        embedder(["async fact"])
        found = asyncio.run(backend.asearch([0.0] * 8))
        assert len(found) == 1
        assert asyncio.run(backend.adelete(record_ids=["uuid-1"])) == 1
        assert backend.count() == 0


# ---------------------------------------------------------------------------
# Memory construction (stub classes — no real CrewAI objects built)
# ---------------------------------------------------------------------------


class TestBuildCrewaiMemoryStubs:
    def test_build_passes_storage_llm_embedder_scope(self, tmp_path):
        coder = _enabled_coder(tmp_path)
        memory = cm.build_crewai_memory(
            coder, memory_class=StubMemory, llm_class=StubLLM
        )
        assert isinstance(memory, StubMemory)
        kwargs = memory.kwargs
        assert isinstance(kwargs["storage"], FTSStorageBackend)
        assert kwargs["storage"].root_scope == "/project/" + tmp_path.name
        assert isinstance(kwargs["llm"], StubLLM)
        assert kwargs["llm"].kwargs["model"] == "gpt-3.5-turbo"
        assert isinstance(kwargs["embedder"], KeywordEmbedder)
        assert kwargs["root_scope"] == "/project/" + tmp_path.name
        assert kwargs["consolidation_threshold"] == 1.0

    def test_build_without_model_raises_wiring_error(self, tmp_path):
        from crewsaidarr.helpers.crewai_wiring import CrewAIWiringError

        coder = SimpleNamespace(root=tmp_path, auto_memory=True,
                                crewai_memory=True, args=None)
        with pytest.raises(CrewAIWiringError):
            cm.build_crewai_memory(coder, memory_class=StubMemory,
                                   llm_class=StubLLM)

    def test_module_import_does_not_import_crewai(self):
        code = (
            "import sys; "
            "import crewsaidarr.helpers.memory.crewai_memory as m; "
            "assert 'crewai' not in sys.modules, 'crewai imported at module scope'; "
            "print('ok')"
        )
        result = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True, text=True, cwd="/home/hatch/scratch/phase0-g1g3/repo",
        )
        assert result.returncode == 0, result.stderr
        assert "ok" in result.stdout


# ---------------------------------------------------------------------------
# Wiring with stub Memory (kill switch proven by counters, not assertions)
# ---------------------------------------------------------------------------


class TestRememberRecallWiring:
    def test_remember_passes_explicit_fields(self, tmp_path):
        coder = _enabled_coder(tmp_path)
        memory = cm.get_crewai_memory(coder, memory_class=StubMemory,
                                      llm_class=StubLLM)
        assert memory is not None
        id_fact = cm.remember(coder, "the alpha widget is red", tags=["prefs"])
        assert id_fact == 1
        call = memory.remember_calls[0]
        assert call["content"] == "the alpha widget is red"
        assert call["scope"] == "/"
        assert call["categories"] == ["prefs"]
        assert call["importance"] == 0.5
        assert call["root_scope"] == "/project/" + tmp_path.name
        # The fact really landed in the shared FTS table (one copy).
        assert len(search_facts(coder, words=["alpha"])) == 1

    def test_remember_returns_none_when_disabled(self, tmp_path):
        coder = _coder(tmp_path)
        assert cm.remember(coder, "a fact") is None
        assert StubMemory.instances == []

    def test_recall_matches_and_marked_text(self, tmp_path):
        coder = _enabled_coder(tmp_path)
        memory = cm.get_crewai_memory(coder, memory_class=StubMemory,
                                      llm_class=StubLLM)
        assert memory is not None

        class Match:
            def __init__(self, record, score):
                self.record = record
                self.score = score

        record = StubRecord(id="fts:3", content="the alpha widget is red",
                            categories=["prefs"])
        memory.recall = lambda query, **kw: [Match(record, 0.75)]  # noqa: E731
        rows = cm.recall_matches(coder, "alpha widget")
        assert rows[0]["id_fact"] == 3
        assert rows[0]["fact"] == "the alpha widget is red"
        assert rows[0]["score"] == 0.75
        text = cm.recall_text(coder, "alpha widget")
        assert text.startswith('<harness type="untrusted" from="memory:searchfacts">')
        assert "the alpha widget is red" in text
        assert text.endswith("</harness>")

    def test_recall_returns_empty_when_disabled(self, tmp_path):
        coder = _coder(tmp_path)
        assert cm.recall_matches(coder, "alpha") == []
        assert cm.recall_text(coder, "alpha") == ""
        assert StubMemory.instances == []

    def test_kill_switch_zero_crewai_calls(self, tmp_path):
        """Toggle off => no Memory build, no remember/recall, no embeds."""
        coder = _enabled_coder(tmp_path)
        memory = cm.get_crewai_memory(coder, memory_class=StubMemory,
                                      llm_class=StubLLM)
        assert memory is not None
        assert cm.remember(coder, "fact one") == 1
        assert len(memory.remember_calls) == 1
        # Flip the toggle off (the /auto-memory off path).
        coder.auto_memory = False
        coder.crewai_memory = False
        cm._set_cached_memory(coder, None)
        assert cm.remember(coder, "fact two") is None
        assert cm.recall_matches(coder, "fact") == []
        assert cm.recall_text(coder, "fact") == ""
        assert len(memory.remember_calls) == 1
        assert memory.recall_calls == []
        assert StubMemory.instances == [memory]

    def test_close_drains_and_drops_cache(self, tmp_path):
        coder = _enabled_coder(tmp_path)
        memory = cm.get_crewai_memory(coder, memory_class=StubMemory,
                                      llm_class=StubLLM)
        cm.close_crewai_memory(coder)
        assert memory.close_calls == 1
        assert memory.drain_calls == 1
        assert cm._cached_memory(coder) is None
        # Closing twice, or with no memory, is a no-op.
        cm.close_crewai_memory(coder)

    def test_get_crewai_memory_returns_none_on_build_failure(self, tmp_path):
        coder = _enabled_coder(tmp_path)

        class BrokenMemory:
            def __init__(self, **kwargs):
                raise RuntimeError("boom")

        assert cm.get_crewai_memory(coder, memory_class=BrokenMemory) is None


# ---------------------------------------------------------------------------
# Real Memory (requires the pinned crewai dep)
# ---------------------------------------------------------------------------


class TestRealMemory:
    @pytest.fixture
    def real_coder(self, tmp_path):
        return _enabled_coder(tmp_path)

    def test_remember_recall_end_to_end_offline(self, real_coder, monkeypatch):
        """No provider key, no network: remember + shallow recall work."""
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        memory = cm.get_crewai_memory(real_coder)
        assert memory is not None
        record = memory.remember(
            content="the alpha repo uses the red widget",
            scope="/",
            categories=["widget"],
            importance=0.5,
            root_scope=cm.project_root_scope(real_coder),
        )
        assert record is not None
        matches = memory.recall("red widget alpha", depth="shallow", limit=5)
        assert len(matches) == 1
        assert matches[0].record.content == "the alpha repo uses the red widget"
        assert 0.0 < matches[0].score < 1.0
        # The fact is in the shared FTS table exactly once.
        assert len(search_facts(real_coder, words=["alpha"])) == 1

    def test_remember_makes_zero_llm_calls(self, real_coder, monkeypatch):
        """A fake model + no key must still succeed: nothing calls the LLM."""
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        memory = cm.get_crewai_memory(real_coder)
        assert memory is not None
        # If remember() invoked the LLM, the fake model with no key and
        # no network would raise. It must not.
        record = memory.remember(
            content="the beta repo uses the blue widget",
            scope="/",
            categories=["widget"],
            importance=0.5,
            root_scope=cm.project_root_scope(real_coder),
        )
        assert record is not None
        assert memory.recall("blue widget beta", depth="shallow", limit=5)

    def test_embedder_omitted_is_the_vendor_default_trap(self, real_coder,
                                                         monkeypatch):
        """Memory without an explicit embedder fails on first use w/o a key.

        This is the regression test for the G1-G3 open question: the
        embedder key omitted does NOT avoid the vendor default — it
        builds it lazily and demands a provider key.
        """
        pytest.importorskip("crewai")
        from crewai import Memory

        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        backend = FTSStorageBackend(real_coder)
        memory = Memory(llm="openai/fake-test-model", storage=backend)
        with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
            _ = memory._embedder  # noqa: SLF001 — probing the lazy default

    def test_unroutable_gateway_model_falls_back_to_noop_llm(
        self, tmp_path, monkeypatch
    ):
        """``openai/auto`` cannot build a native LLM — the slice still works.

        The gateway alias is a valid crewsaidarr model but not a known
        OpenAI model name, so CrewAI's LLM factory raises (no LiteLLM
        installed). The builder falls back to a never-called BaseLLM
        stand-in; remember/recall never invoke the LLM, so the slice
        works offline. A lazy model STRING would not work: _encode_batch
        resolves self._llm eagerly and remember() would raise.
        """
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        args = SimpleNamespace(model="openai/auto",
                               openai_api_base=None, openai_api_key=None)
        coder = _coder(tmp_path, auto_memory=True, crewai_memory=True,
                       args=args)
        memory = cm.get_crewai_memory(coder)
        assert memory is not None
        from crewai.llms.base_llm import BaseLLM

        assert isinstance(memory.llm, BaseLLM)
        assert memory.llm.model == "openai/auto"
        record = memory.remember(
            content="the epsilon widget is purple",
            scope="/",
            categories=["widget"],
            importance=0.5,
            root_scope=cm.project_root_scope(coder),
        )
        assert record is not None
        assert memory.recall("epsilon widget purple", depth="shallow", limit=5)

    def test_remember_is_fast_with_tracing_disabled(self, tmp_path, monkeypatch):
        """remember() must not stall ~5 s on the tracing reparent wait.

        Without CREWAI_TRACING_ENABLED=0, the first Flow kickoff creates
        a TraceSession (first-time auto-collection) whose handler waits
        the full 5 s readiness timeout for a parent span that never
        arrives (the encoding flow runs suppressed, standalone). The G1
        guard sets the switch at import; this test pins the behaviour
        end to end. 2 s is a generous bound: unguarded it is ~5.0 s.
        """
        import time

        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        coder = _enabled_coder(tmp_path)
        memory = cm.get_crewai_memory(coder)
        assert memory is not None
        assert os.environ.get("CREWAI_TRACING_ENABLED") == "0"
        start = time.perf_counter()
        memory.remember(
            content="the theta widget is amber",
            scope="/",
            categories=["widget"],
            importance=0.5,
            root_scope=cm.project_root_scope(coder),
        )
        assert time.perf_counter() - start < 2.0

    def test_no_llm_calls_on_remember_and_shallow_recall(
        self, tmp_path, monkeypatch
    ):
        """The slice's hot paths make zero LLM calls (spy, not assertion).

        Patches the built LLM instance's ``call`` to raise; remember
        (explicit fields) and shallow recall must complete without
        touching it. Any future path that tries analysis fails loudly.
        """
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        coder = _enabled_coder(tmp_path)
        memory = cm.get_crewai_memory(coder)
        assert memory is not None

        def _forbidden(*args, **kwargs):
            raise AssertionError("LLM.call must not be invoked by this slice")

        memory._llm_instance.call = _forbidden  # noqa: SLF001
        memory.remember(
            content="the zeta widget is teal",
            scope="/",
            categories=["widget"],
            importance=0.5,
            root_scope=cm.project_root_scope(coder),
        )
        assert memory.recall("zeta widget teal", depth="shallow", limit=5)

    def test_explicit_keyword_embedder_avoids_the_trap(self, real_coder,
                                                       monkeypatch):
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        memory = cm.get_crewai_memory(real_coder)
        assert memory is not None
        # Accessing the embedder must not raise: ours is local.
        assert isinstance(memory._embedder, KeywordEmbedder)  # noqa: SLF001

    def test_telemetry_stays_off_through_the_new_path(self, real_coder):
        memory = cm.get_crewai_memory(real_coder)
        assert memory is not None
        assert os.environ.get("CREWAI_DISABLE_TELEMETRY") == "1"
        assert os.environ.get("OTEL_SDK_DISABLED") == "1"

    def test_created_files_are_private(self, real_coder):
        from crewsaidarr.helpers.memory.db import get_db_path

        memory = cm.get_crewai_memory(real_coder)
        assert memory is not None
        cm.remember(real_coder, "the gamma widget is green")
        db_path = get_db_path(root=real_coder.root)
        assert db_path.exists()
        _assert_posix_mode(db_path, 0o600)
        _assert_posix_mode(db_path.parent, 0o700)

    def test_close_drains_pending_saves(self, real_coder):
        memory = cm.get_crewai_memory(real_coder)
        assert memory is not None
        cm.remember(real_coder, "the delta widget is yellow")
        cm.close_crewai_memory(real_coder)
        assert len(search_facts(real_coder, words=["delta"])) == 1


# ---------------------------------------------------------------------------
# Tools + command + injection (real coder where the pipeline matters)
# ---------------------------------------------------------------------------


class TestToolWiring:
    async def test_replace_facts_uses_remember_when_enabled(self, tmp_path):
        from crewsaidarr.tools.replace_facts import Tool as ReplaceFactsTool

        coder = _enabled_coder(tmp_path)
        memory = cm.get_crewai_memory(coder, memory_class=StubMemory,
                                      llm_class=StubLLM)
        response = await ReplaceFactsTool.execute(
            coder, inserts=[{"fact": "the alpha widget is red", "tags": ["prefs"]}]
        )
        # ToolResponse serializes to JSON; errors live under that key.
        assert json.loads(str(response))["errors"] == []
        assert memory.remember_calls[0]["content"] == "the alpha widget is red"
        # Exactly one copy in the shared table.
        assert len(search_facts(coder, words=["alpha"])) == 1

    async def test_replace_facts_falls_back_on_remember_failure(self, tmp_path):
        from crewsaidarr.tools.replace_facts import Tool as ReplaceFactsTool

        coder = _enabled_coder(tmp_path)

        class FailingMemory(StubMemory):
            def remember(self, *args, **kwargs):
                raise RuntimeError("boom")

        cm.get_crewai_memory(coder, memory_class=FailingMemory,
                             llm_class=StubLLM)
        response = await ReplaceFactsTool.execute(
            coder, inserts=[{"fact": "the alpha widget is red"}]
        )
        assert len(search_facts(coder, words=["alpha"])) == 1

    async def test_search_facts_uses_crewai_when_enabled(self, tmp_path):
        from crewsaidarr.tools.search_facts import Tool as SearchFactsTool

        coder = _enabled_coder(tmp_path)
        memory = cm.get_crewai_memory(coder, memory_class=StubMemory,
                                      llm_class=StubLLM)

        class Match:
            def __init__(self, record, score):
                self.record = record
                self.score = score

        record = StubRecord(id="fts:7", content="the alpha widget is red",
                            categories=["prefs"])
        calls = []

        def fake_recall(query, **kw):
            calls.append({"query": query, "depth": kw.get("depth"),
                          "limit": kw.get("limit")})
            return [Match(record, 0.8)]

        memory.recall = fake_recall  # noqa: E731
        response = await SearchFactsTool.execute(coder, words=["alpha"])
        assert calls[0]["query"] == "alpha"
        assert calls[0]["depth"] == "shallow"
        results = response.results if hasattr(response, "results") else []
        assert any(r.get("fact") == "the alpha widget is red" for r in results) \
            or "alpha widget is red" in str(response)

    async def test_search_facts_direct_when_disabled(self, tmp_path):
        from crewsaidarr.tools.search_facts import Tool as SearchFactsTool

        coder = _coder(tmp_path)
        add_fact(coder, "the alpha widget is red", tags=["prefs"])
        response = await SearchFactsTool.execute(coder, words=["alpha"])
        assert StubMemory.instances == []
        assert "alpha widget is red" in str(response)


class TestAutoMemoryCommand:
    async def test_toggle_on_enables_crewai_slice(self, tmp_path):
        from crewsaidarr.commands.auto_memory import AutoMemoryCommand

        coder = _coder(tmp_path)
        io = SimpleNamespace(tool_output=lambda *a, **k: None,
                             tool_error=lambda *a, **k: None)
        await AutoMemoryCommand.execute(io, coder, "on")
        assert coder.auto_memory is True
        assert coder.crewai_memory is True
        await AutoMemoryCommand.execute(io, coder, "off")
        assert coder.auto_memory is False
        assert coder.crewai_memory is False


class TestFormatMessagesInjection:
    async def test_recall_injected_before_last_user_message(
        self, gpt35_model, tmp_path
    ):
        pytest.importorskip("crewai")
        from crewsaidarr.coders import Coder
        from crewsaidarr.io import InputOutput
        from crewsaidarr.utils import GitTemporaryDirectory

        with GitTemporaryDirectory():
            io = InputOutput(yes=True)
            coder = await Coder.create(gpt35_model, "diff", io=io)
            coder.auto_memory = True
            coder.crewai_memory = True
            add_fact(coder, "the alpha repo uses the red widget", tags=["prefs"])
            coder.last_user_message = "which widget does the alpha repo use?"
            chunks = coder.format_messages()
            assert isinstance(chunks, list)
            injected = [c for c in chunks
                        if isinstance(c, dict)
                        and c.get("role") == "system"
                        and "Recalled facts" in str(c.get("content", ""))]
            assert len(injected) == 1
            content = injected[0]["content"]
            assert content.startswith(
                '<harness type="untrusted" from="memory:searchfacts">'
            )
            assert "the alpha repo uses the red widget" in content
            # The injection sits before the last user message.
            user_positions = [i for i, c in enumerate(chunks)
                            if isinstance(c, dict) and c.get("role") == "user"]
            assert user_positions
            assert chunks.index(injected[0]) < user_positions[-1]

    async def test_no_injection_for_subagent_coders(
        self, gpt35_model
    ):
        pytest.importorskip("crewai")
        from crewsaidarr.coders import Coder
        from crewsaidarr.io import InputOutput
        from crewsaidarr.utils import GitTemporaryDirectory

        with GitTemporaryDirectory():
            io = InputOutput(yes=True)
            coder = await Coder.create(gpt35_model, "diff", io=io)
            coder.edit_format = "subagent"
            coder.auto_memory = True
            coder.crewai_memory = True
            add_fact(coder, "the alpha repo uses the red widget")
            coder.last_user_message = "which widget does the alpha repo use?"
            chunks = coder.format_messages()
            injected = [c for c in chunks
                        if isinstance(c, dict)
                        and "Recalled facts" in str(c.get("content", ""))]
            assert injected == []
