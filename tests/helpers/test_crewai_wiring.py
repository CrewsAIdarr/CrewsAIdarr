"""Tests for the single CrewAI construction site (Phase 0 gate G2).

Covers: the config (no defaults, empty model raises), config-from-args
(never reads ambient environment), the builders (stub classes recording
constructor kwargs), the lazy-import proof, and the banned-literal grep
test over the wiring module source.

The banned default literals live ONLY in this test file, never in the
wiring module — including its docstrings and comments.
"""

import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from crewsaidarr.helpers import crewai_wiring as wiring
from crewsaidarr.helpers.crewai_wiring import (
    CrewAIConfig,
    CrewAIWiringError,
    build_embedder,
    build_llm,
    build_memory,
    build_memory_kwargs,
    crewai_config_from_args,
)

# CrewAI's vendor defaults. These strings must never appear in the wiring
# module (code, docstrings, or comments) — only here, in the test that
# polices them.
BANNED_DEFAULT_MODEL = "gpt-6-luna"
BANNED_DEFAULT_EMBEDDER = "text-embedding-3-large"
BANNED_AMBIENT_KEY = "OPENAI_API_KEY"


class StubLLM:
    def __init__(self, **kwargs):
        self.kwargs = kwargs


class StubMemory:
    def __init__(self, **kwargs):
        self.kwargs = kwargs


@pytest.fixture
def config():
    return CrewAIConfig(
        model="openai/my-model",
        api_base="http://localhost:3588/v1",
        api_key="elx_test_key",
    )


def test_config_requires_nonempty_model():
    with pytest.raises(CrewAIWiringError):
        CrewAIConfig(model="")
    with pytest.raises(CrewAIWiringError):
        CrewAIConfig(model="   ")
    with pytest.raises(CrewAIWiringError):
        CrewAIConfig(model=None)


def test_config_is_frozen(config):
    with pytest.raises(AttributeError):
        config.model = "other-model"


def test_config_from_args_takes_configured_model():
    args = SimpleNamespace(
        model="openai/my-model",
        openai_api_base="http://localhost:3588/v1",
        openai_api_key="elx_test_key",
    )
    cfg = crewai_config_from_args(args)
    assert cfg.model == "openai/my-model"
    assert cfg.api_base == "http://localhost:3588/v1"
    assert cfg.api_key == "elx_test_key"
    assert cfg.embedder_model is None


def test_config_from_args_missing_attrs_default_to_none():
    cfg = crewai_config_from_args(SimpleNamespace(model="ollama/llama3"))
    assert cfg.model == "ollama/llama3"
    assert cfg.api_base is None
    assert cfg.api_key is None


def test_config_from_args_never_reads_ambient_environment(monkeypatch):
    # Even with an ambient key set, the wiring takes only what args carry.
    monkeypatch.setenv(BANNED_AMBIENT_KEY, "sk-ambient-should-not-leak")
    cfg = crewai_config_from_args(SimpleNamespace(model="ollama/llama3"))
    assert cfg.api_key is None
    cfg2 = crewai_config_from_args(
        SimpleNamespace(model="ollama/llama3", openai_api_key="explicit-key")
    )
    assert cfg2.api_key == "explicit-key"


def test_config_from_args_model_object_with_name():
    model_obj = SimpleNamespace(name="openai/named-model")
    cfg = crewai_config_from_args(SimpleNamespace(model=model_obj))
    assert cfg.model == "openai/named-model"


def test_build_llm_passes_configured_values(config):
    llm = build_llm(config, llm_class=StubLLM)
    assert llm.kwargs == {
        "model": "openai/my-model",
        "api_key": "elx_test_key",
        "base_url": "http://localhost:3588/v1",
    }


def test_build_llm_without_crewai_installed_raises(config, monkeypatch):
    # Negative control: no crewai importable, no stub — the lazy import
    # must fail loudly instead of building from a default. crewai is a
    # pinned dependency now, so absence is simulated by blocking the
    # import (None in sys.modules makes the import raise ImportError).
    monkeypatch.setitem(sys.modules, "crewai", None)
    with pytest.raises(CrewAIWiringError, match="crewai is not installed"):
        build_llm(config)


def test_build_embedder_requires_all_three_fields():
    base = CrewAIConfig(model="openai/my-model")
    with pytest.raises(CrewAIWiringError, match="embedder_provider"):
        build_embedder(base)
    with pytest.raises(CrewAIWiringError):
        build_embedder(
            CrewAIConfig(
                model="openai/my-model",
                embedder_provider="ollama",
                embedder_model="nomic-embed-text",
            )
        )


def test_build_embedder_returns_provider_dict():
    cfg = CrewAIConfig(
        model="openai/my-model",
        embedder_provider="ollama",
        embedder_model="nomic-embed-text",
        embedder_base_url="http://localhost:11434",
    )
    assert build_embedder(cfg) == {
        "provider": "ollama",
        "config": {"model": "nomic-embed-text", "base_url": "http://localhost:11434"},
    }


def test_build_memory_kwargs_omits_embedder_by_default(config):
    kwargs = build_memory_kwargs(config, storage="fake-storage", llm_class=StubLLM)
    assert kwargs["storage"] == "fake-storage"
    assert isinstance(kwargs["llm"], StubLLM)
    assert kwargs["llm"].kwargs["model"] == "openai/my-model"
    assert "embedder" not in kwargs  # omitted entirely, never None


def test_build_memory_kwargs_includes_embedder_when_asked():
    cfg = CrewAIConfig(
        model="openai/my-model",
        embedder_provider="ollama",
        embedder_model="nomic-embed-text",
        embedder_base_url="http://localhost:11434",
    )
    kwargs = build_memory_kwargs(
        cfg, storage="fake-storage", include_embedder=True, llm_class=StubLLM
    )
    assert kwargs["embedder"]["provider"] == "ollama"
    assert kwargs["embedder"]["config"]["model"] == "nomic-embed-text"


def test_build_memory_passes_kwargs_to_class(config):
    memory = build_memory(
        config, storage="fake-storage", memory_class=StubMemory, llm_class=StubLLM
    )
    assert memory.kwargs["storage"] == "fake-storage"
    assert isinstance(memory.kwargs["llm"], StubLLM)
    assert "embedder" not in memory.kwargs


def test_build_memory_without_crewai_installed_raises(config, monkeypatch):
    # Absence simulated as in test_build_llm_without_crewai_installed_raises.
    monkeypatch.setitem(sys.modules, "crewai", None)
    with pytest.raises(CrewAIWiringError, match="crewai is not installed"):
        build_memory(config, storage="fake-storage")


def test_wiring_module_has_no_banned_literals():
    src = Path(wiring.__file__).read_text()
    for banned in (BANNED_DEFAULT_MODEL, BANNED_DEFAULT_EMBEDDER, BANNED_AMBIENT_KEY):
        assert banned not in src, f"banned literal in wiring module: {banned}"
    assert "os.environ" not in src
    assert "os.getenv" not in src


def test_importing_wiring_does_not_import_crewai(tmp_path):
    # Session-state assertion: crewai may already be imported by an
    # earlier test in this session, so the check runs in a clean
    # subprocess (mirrors the telemetry probe below).
    repo_root = Path(__file__).resolve().parents[2]
    probe = (
        "import sys;" "import crewsaidarr.helpers.crewai_wiring;" "print('crewai' in sys.modules)"
    )
    env = {
        "PATH": os.environ["PATH"],
        "PYTHONPATH": str(repo_root),
        "HOME": str(tmp_path),
    }
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == "False"


def test_wiring_import_disables_telemetry_in_clean_subprocess(tmp_path):
    """Negative control: in a clean env the switches are absent until the
    wiring module is imported, which disables telemetry at import time."""
    repo_root = Path(__file__).resolve().parents[2]
    probe = (
        "import os;"
        "print('before', os.environ.get('CREWAI_DISABLE_TELEMETRY'), "
        "os.environ.get('OTEL_SDK_DISABLED'), "
        "os.environ.get('CREWAI_TRACING_ENABLED'));"
        "import crewsaidarr.helpers.crewai_wiring;"
        "print('after', os.environ.get('CREWAI_DISABLE_TELEMETRY'), "
        "os.environ.get('OTEL_SDK_DISABLED'), "
        "os.environ.get('CREWAI_TRACING_ENABLED'))"
    )
    env = {
        "PATH": os.environ["PATH"],
        "PYTHONPATH": str(repo_root),
        "HOME": str(tmp_path),
    }
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    assert "before None None None" in proc.stdout
    assert "after 1 1 0" in proc.stdout
