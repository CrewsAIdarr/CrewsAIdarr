"""CrewAI telemetry shut-off (Phase 0 security gate G1).

CrewAI reports usage telemetry by default. That egress must never happen
from crewsaidarr: the telemetry switch is forced off in-process, at
startup, before any CrewAI import — never by relying on the user's shell
environment.

The two switches named by the gate are honoured by CrewAI itself
(``CREWAI_DISABLE_TELEMETRY``) and by the OpenTelemetry SDK
(``OTEL_SDK_DISABLED``). Both are force-set to ``"1"`` here, overriding
whatever the ambient environment holds.

There is a third switch, for a separate subsystem: CrewAI's *tracing*
session (``CREWAI_TRACING_ENABLED``). CrewAI's own ``_tracing_disabled``
states that ``OTEL_SDK_DISABLED`` is *not* a tracing opt-out — tracing
has its own. When tracing is not explicitly disabled, the first Flow
kickoff creates a ``TraceSession`` (first-time auto-collection) and
registers its tracing handlers on the event bus — even for a standalone
``Memory``, whose encoding flow runs suppressed with no parent span.
The handler then waits the full 5 s readiness timeout for a parent
span that never arrives (``_reparent_suppressed_flow_children``), so
every ``Memory.remember()`` stalls ~5 s. Gate G1 therefore force-sets
``CREWAI_TRACING_ENABLED`` to ``"0"`` as well. (Verified live against
crewai 1.15.45, Phase 2: remember() 5.0 s per call without it,
milliseconds with it.)

The same module also carries the driven-run guards (``--no-check-update``
already exists as a flag; see ``args.py``): a driven run must not phone
home to PyPI for a version check either.
"""

from __future__ import annotations

import os
from typing import Any

# Switches named by gate G1. Values are force-set, never merely defaulted.
CREWAI_DISABLE_TELEMETRY = "CREWAI_DISABLE_TELEMETRY"
OTEL_SDK_DISABLED = "OTEL_SDK_DISABLED"
CREWAI_TRACING_ENABLED = "CREWAI_TRACING_ENABLED"

# Telemetry switches (force-set to "1") and the tracing switch
# (force-set to "0" — CrewAI's _tracing_disabled recognises "false"/"0").
_FORCED_ENV_VARS = {
    CREWAI_DISABLE_TELEMETRY: "1",
    OTEL_SDK_DISABLED: "1",
    CREWAI_TRACING_ENABLED: "0",
}

# CrewAI treats these (case-insensitive) as "telemetry off".
_TRUTHY = ("1", "true", "yes", "on")

# CrewAI's _tracing_disabled recognises these as "tracing off".
_TRACING_OFF = ("false", "0")


def disable_crewai_telemetry() -> dict[str, str | None]:
    """Force CrewAI / OpenTelemetry telemetry off in this process.

    The two telemetry switches are set to ``"1"`` and the tracing
    switch to ``"0"``, overriding any ambient value. Returns the
    previous values (``None`` where a variable was unset) so a caller
    can restore them. Idempotent: calling it twice leaves the switches
    at their forced values and reports those as the previous values.
    """
    previous: dict[str, str | None] = {}
    for name, value in _FORCED_ENV_VARS.items():
        previous[name] = os.environ.get(name)
        os.environ[name] = value
    return previous


def telemetry_disabled() -> bool:
    """Return True when the telemetry switches say telemetry is off."""
    for name in (CREWAI_DISABLE_TELEMETRY, OTEL_SDK_DISABLED):
        value = os.environ.get(name)
        if value is not None and value.strip().lower() in _TRUTHY:
            return True
    return False


def tracing_disabled() -> bool:
    """Return True when the tracing switch says tracing is off."""
    value = os.environ.get(CREWAI_TRACING_ENABLED)
    return value is not None and value.strip().lower() in _TRACING_OFF


def configured_otel_exporters(provider: Any = None) -> list[str]:
    """Return the class names of the OTel span exporters currently configured.

    Inspects the global tracer provider when the OpenTelemetry SDK is
    importable and a real ``TracerProvider`` is installed; returns ``[]``
    when OTel is absent, when the provider is the no-op proxy, or when the
    provider has no span processors with exporters. A non-empty return
    means telemetry has an egress path and gate G1 is violated.
    """
    try:
        from opentelemetry import trace
        from opentelemetry.sdk.trace import TracerProvider
    except ImportError:
        return []

    if provider is None:
        provider = trace.get_tracer_provider()
    if not isinstance(provider, TracerProvider):
        return []

    names: list[str] = []
    # SDK 1.45 names it _active_span_processor; older SDKs _multi_span_processor.
    multi = getattr(provider, "_active_span_processor", None)
    if multi is None:
        multi = getattr(provider, "_multi_span_processor", None)
    processors = getattr(multi, "_span_processors", ()) if multi is not None else ()
    for processor in processors:
        exporter = getattr(processor, "span_exporter", None)
        names.append(type(exporter).__name__ if exporter is not None else type(processor).__name__)
    return names


def apply_driven_run_guards(args: Any) -> Any:
    """Apply the driven-run guards to a parsed-args namespace (G1).

    Forces the version check off (``args.check_update = False``) and
    disables CrewAI telemetry in-process. The ``check_update`` attribute
    is only touched when the namespace already has it. Returns ``args``
    unchanged in shape. Idempotent.
    """
    if hasattr(args, "check_update"):
        args.check_update = False
    disable_crewai_telemetry()
    return args
