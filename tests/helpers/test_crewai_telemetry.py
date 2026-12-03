"""Tests for the CrewAI telemetry shut-off (Phase 0 gate G1).

Covers: the telemetry switches are force-set (not merely defaulted), the
predicate, the OTel exporter inspector, and the driven-run guards.
"""

import os
from types import SimpleNamespace

import pytest

from crewsaidarr.helpers import crewai_telemetry as tel

TELEMETRY_VARS = ("CREWAI_DISABLE_TELEMETRY", "OTEL_SDK_DISABLED")
ALL_VARS = TELEMETRY_VARS + ("CREWAI_TRACING_ENABLED",)


@pytest.fixture(autouse=True)
def clean_telemetry_env(monkeypatch):
    """Each test starts with no telemetry/tracing switch set."""
    for name in ALL_VARS:
        monkeypatch.delenv(name, raising=False)
    yield
    for name in ALL_VARS:
        monkeypatch.delenv(name, raising=False)


def test_disable_sets_both_switches_from_unset():
    previous = tel.disable_crewai_telemetry()
    assert previous == {name: None for name in ALL_VARS}
    assert os.environ["CREWAI_DISABLE_TELEMETRY"] == "1"
    assert os.environ["OTEL_SDK_DISABLED"] == "1"
    assert os.environ["CREWAI_TRACING_ENABLED"] == "0"
    assert tel.telemetry_disabled()
    assert tel.tracing_disabled()


def test_disable_overrides_ambient_values(monkeypatch):
    monkeypatch.setenv("CREWAI_DISABLE_TELEMETRY", "0")
    monkeypatch.setenv("OTEL_SDK_DISABLED", "false")
    monkeypatch.setenv("CREWAI_TRACING_ENABLED", "1")
    assert not tel.telemetry_disabled()
    assert not tel.tracing_disabled()
    previous = tel.disable_crewai_telemetry()
    assert previous == {
        "CREWAI_DISABLE_TELEMETRY": "0",
        "OTEL_SDK_DISABLED": "false",
        "CREWAI_TRACING_ENABLED": "1",
    }
    assert os.environ["CREWAI_DISABLE_TELEMETRY"] == "1"
    assert os.environ["OTEL_SDK_DISABLED"] == "1"
    assert os.environ["CREWAI_TRACING_ENABLED"] == "0"
    assert tel.telemetry_disabled()
    assert tel.tracing_disabled()


def test_disable_is_idempotent():
    tel.disable_crewai_telemetry()
    previous = tel.disable_crewai_telemetry()
    assert previous == {
        "CREWAI_DISABLE_TELEMETRY": "1",
        "OTEL_SDK_DISABLED": "1",
        "CREWAI_TRACING_ENABLED": "0",
    }
    assert os.environ["CREWAI_DISABLE_TELEMETRY"] == "1"
    assert os.environ["OTEL_SDK_DISABLED"] == "1"
    assert os.environ["CREWAI_TRACING_ENABLED"] == "0"


@pytest.mark.parametrize("value", ["1", "true", "True", "TRUE", "yes", "on", "ON"])
def test_telemetry_disabled_truthy_values(monkeypatch, value):
    monkeypatch.setenv("CREWAI_DISABLE_TELEMETRY", value)
    assert tel.telemetry_disabled()


@pytest.mark.parametrize("value", ["0", "false", "no", "off", ""])
def test_telemetry_disabled_falsy_values(monkeypatch, value):
    monkeypatch.setenv("CREWAI_DISABLE_TELEMETRY", value)
    assert not tel.telemetry_disabled()


@pytest.mark.parametrize("value", ["0", "false", "False", "FALSE"])
def test_tracing_disabled_off_values(monkeypatch, value):
    monkeypatch.setenv("CREWAI_TRACING_ENABLED", value)
    assert tel.tracing_disabled()


@pytest.mark.parametrize("value", ["1", "true", "yes", "on", ""])
def test_tracing_disabled_on_values(monkeypatch, value):
    monkeypatch.setenv("CREWAI_TRACING_ENABLED", value)
    assert not tel.tracing_disabled()


def test_tracing_disabled_unset(monkeypatch):
    monkeypatch.delenv("CREWAI_TRACING_ENABLED", raising=False)
    assert not tel.tracing_disabled()


def test_configured_exporters_empty_with_noop_provider():
    # The default global provider is the no-op proxy: no egress path.
    assert tel.configured_otel_exporters() == []


def test_configured_exporters_reports_a_configured_exporter():
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
        InMemorySpanExporter,
    )

    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(BatchSpanProcessor(exporter))
    assert tel.configured_otel_exporters(provider) == ["InMemorySpanExporter"]


def test_configured_exporters_empty_provider_without_processors():
    from opentelemetry.sdk.trace import TracerProvider

    assert tel.configured_otel_exporters(TracerProvider()) == []


def test_apply_driven_run_guards_forces_check_update_off():
    args = SimpleNamespace(check_update=True)
    result = tel.apply_driven_run_guards(args)
    assert result is args
    assert args.check_update is False
    assert os.environ["CREWAI_DISABLE_TELEMETRY"] == "1"
    assert os.environ["OTEL_SDK_DISABLED"] == "1"


def test_apply_driven_run_guards_is_idempotent():
    args = SimpleNamespace(check_update=True)
    tel.apply_driven_run_guards(args)
    tel.apply_driven_run_guards(args)
    assert args.check_update is False


def test_main_hooks_telemetry_shutoff():
    """Static guard: main() must call the telemetry shut-off before any
    CrewAI import can happen (the hook itself is three lines in main.py)."""
    from pathlib import Path

    main_src = (Path(__file__).resolve().parents[2] / "crewsaidarr" / "main.py").read_text()
    assert "from crewsaidarr.helpers.crewai_telemetry import disable_crewai_telemetry" in main_src
    assert "disable_crewai_telemetry()" in main_src


def test_apply_driven_run_guards_without_check_update_attr():
    args = SimpleNamespace()
    result = tel.apply_driven_run_guards(args)
    assert result is args
    assert not hasattr(args, "check_update")
    assert os.environ["CREWAI_DISABLE_TELEMETRY"] == "1"
