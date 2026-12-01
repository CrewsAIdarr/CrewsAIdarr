"""CrewAI telemetry shut-off (Phase 0 security gate G1).

CrewAI reports usage telemetry by default. That egress must never happen
from crewsaidarr: the telemetry switch is forced off in-process, at
startup, before any CrewAI import — never by relying on the user's shell
environment.

The two switches named by the gate are honoured by CrewAI itself
(``CREWAI_DISABLE_TELEMETRY``) and by the OpenTelemetry SDK
(``OTEL_SDK_DISABLED``). Both are force-set to ``"1"`` here, overriding
whatever the ambient environment holds. There is no third switch: the
similar-looking opt-out name is not present in CrewAI's source and must
not be used.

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

_TELEMETRY_ENV_VARS = (CREWAI_DISABLE_TELEMETRY, OTEL_SDK_DISABLED)

# CrewAI treats these (case-insensitive) as "telemetry off".
_TRUTHY = ("1", "true", "yes", "on")


def disable_crewai_telemetry() -> dict[str, str | None]:
    """Force CrewAI / OpenTelemetry telemetry off in this process.

    Both gate switches are set to ``"1"``, overriding any ambient value.
    Returns the previous values (``None`` where a variable was unset) so a
    caller can restore them. Idempotent: calling it twice leaves the
    switches at ``"1"`` and reports ``"1"`` as the previous values.
    """
    previous: dict[str, str | None] = {}
    for name in _TELEMETRY_ENV_VARS:
        previous[name] = os.environ.get(name)
        os.environ[name] = "1"
    return previous


def telemetry_disabled() -> bool:
    """Return True when the telemetry switches say telemetry is off."""
    for name in _TELEMETRY_ENV_VARS:
        value = os.environ.get(name)
        if value is not None and value.strip().lower() in _TRUTHY:
            return True
    return False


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
