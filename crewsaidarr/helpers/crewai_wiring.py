"""Single construction site for CrewAI LLM / embedder / Memory (Phase 0 gate G2).

Every CrewAI object in crewsaidarr is built here, from the user's
configured model and an explicit embedder — never from a vendor default.
The module takes a model string and explicit endpoint/key values; it never
consults ambient environment variables for keys, and it never falls back
to a default model or embedder when one is not supplied (it raises
instead).

Model strings come from crewsaidarr's own resolution (the model the user
configured, as resolved by ``main_async`` — e.g. a gateway-routed model),
not from any third-party convention. Note on the dispatcher: crewsaidarr's
LLM dispatcher is in-house. The ``litellm_compat`` module is a
LiteLLM-shaped facade over ``crewsaidarr.helpers.llms``; the real LiteLLM
package is not a dependency anywhere. CrewAI's own ``LLM`` class uses its
own routing internally once installed — that is Phase 2's concern, not
this module's; this module only hands it the configured model string plus
explicit endpoint/key values.

``crewai`` is deliberately NOT a dependency (gate G7). The real classes
are imported lazily inside the builders, and every builder accepts an
injectable class so tests can pass stubs that record their constructor
arguments. Importing this module must not import ``crewai``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from crewsaidarr.helpers.crewai_telemetry import disable_crewai_telemetry

# The telemetry guard travels with the wiring: importing this module
# disables telemetry in-process, before any CrewAI import can happen.
disable_crewai_telemetry()


class CrewAIWiringError(Exception):
    """Raised when the CrewAI wiring is asked to build from incomplete input."""


@dataclass(frozen=True)
class CrewAIConfig:
    """Everything a CrewAI object needs, with no vendor defaults anywhere.

    ``model`` is required and must be non-empty. Endpoint/key/embedder
    fields are optional (``None`` means "not supplied"); the builders
    raise rather than substituting a default when a required one is
    missing.
    """

    model: str
    api_base: str | None = None
    api_key: str | None = None
    embedder_model: str | None = None
    embedder_provider: str | None = None
    embedder_base_url: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.model, str) or not self.model.strip():
            raise CrewAIWiringError(
                "CrewAIConfig requires a non-empty model string; "
                "refusing to fall back to a default model."
            )


def crewai_config_from_args(
    args: Any,
    embedder_model: str | None = None,
    embedder_provider: str | None = None,
    embedder_base_url: str | None = None,
) -> CrewAIConfig:
    """Build a :class:`CrewAIConfig` from a parsed-args namespace.

    The model comes from ``args.model`` as resolved by ``main_async`` (a
    plain model string). Endpoint and key come from ``args.openai_api_base``
    / ``args.openai_api_key`` — the CLI layer already resolves those from
    flags or environment; this layer never reads the ambient environment
    itself. Embedder settings are passed explicitly by the caller.
    """
    model = getattr(args, "model", None)
    if isinstance(model, str):
        model_str = model
    elif model is not None and isinstance(getattr(model, "name", None), str):
        model_str = model.name
    elif model is None:
        model_str = ""
    else:
        raise CrewAIWiringError(
            "args.model must be a model string (or an object with a string .name); "
            f"got {type(model).__name__}."
        )
    return CrewAIConfig(
        model=model_str,
        api_base=getattr(args, "openai_api_base", None),
        api_key=getattr(args, "openai_api_key", None),
        embedder_model=embedder_model,
        embedder_provider=embedder_provider,
        embedder_base_url=embedder_base_url,
    )


def build_llm(config: CrewAIConfig, llm_class: Any = None) -> Any:
    """Build the CrewAI LLM for the configured model.

    The real class is imported lazily (the import is slow — tens of
    seconds — so it happens here, not at module scope); pass
    ``llm_class`` to inject a stub in tests. Only the configured model,
    key, and endpoint are passed — nothing else.
    """
    if llm_class is None:
        try:
            from crewai import LLM as llm_class
        except ImportError as exc:
            raise CrewAIWiringError(
                "crewai is not installed; the CrewAI LLM cannot be built."
            ) from exc
    return llm_class(model=config.model, api_key=config.api_key, base_url=config.api_base)


def build_embedder(config: CrewAIConfig) -> dict[str, Any]:
    """Build the CrewAI embedder config dict from explicit settings.

    Returns the provider dict (that dict *is* the artifact CrewAI
    consumes). Provider, model, and endpoint are all required: a missing
    one raises rather than falling back to a default embedder.
    """
    missing = [
        name
        for name, value in (
            ("embedder_provider", config.embedder_provider),
            ("embedder_model", config.embedder_model),
            ("embedder_base_url", config.embedder_base_url),
        )
        if not value
    ]
    if missing:
        raise CrewAIWiringError(
            "Refusing to build an embedder without explicit settings; missing: "
            + ", ".join(missing)
            + ". Pass all three or omit the embedder entirely."
        )
    return {
        "provider": config.embedder_provider,
        "config": {"model": config.embedder_model, "base_url": config.embedder_base_url},
    }


def build_memory_kwargs(
    config: CrewAIConfig,
    storage: Any,
    include_embedder: bool = False,
    llm_class: Any = None,
    embedder_instance: Any = None,
    root_scope: str | None = None,
    consolidation_threshold: float | None = None,
) -> dict[str, Any]:
    """Build the keyword arguments for ``crewai.Memory``.

    Always passes the configured analysis LLM (built here) — never the
    class default. The ``embedder`` key is omitted entirely when the
    step does not need one (keyword search), rather than passed as
    ``None`` — unless the caller supplies an explicit embedder instance
    (``embedder_instance``), which is passed through as-is; that is how
    the Phase 2 keyword slice avoids the vendor-default embedder (the
    key is always present with a local callable, never omitted).
    ``storage`` is the caller's per-project backend instance.
    ``root_scope`` and ``consolidation_threshold`` are passed through
    only when the caller supplies them (the installed ``Memory``
    accepts both; the Phase 2 slice roots the memory at the project
    scope and disables LLM consolidation on write).
    """
    kwargs: dict[str, Any] = {
        "storage": storage,
        "llm": build_llm(config, llm_class=llm_class),
    }
    if include_embedder:
        kwargs["embedder"] = build_embedder(config)
    if embedder_instance is not None:
        kwargs["embedder"] = embedder_instance
    if root_scope is not None:
        kwargs["root_scope"] = root_scope
    if consolidation_threshold is not None:
        kwargs["consolidation_threshold"] = consolidation_threshold
    return kwargs


def build_memory(
    config: CrewAIConfig,
    storage: Any,
    memory_class: Any = None,
    include_embedder: bool = False,
    llm_class: Any = None,
    embedder_instance: Any = None,
    root_scope: str | None = None,
    consolidation_threshold: float | None = None,
) -> Any:
    """Build a ``crewai.Memory`` from the configured LLM/embedder/storage.

    The real class is imported lazily; pass ``memory_class`` to inject a
    stub in tests.
    """
    if memory_class is None:
        try:
            from crewai import Memory as memory_class
        except ImportError as exc:
            raise CrewAIWiringError(
                "crewai is not installed; CrewAI Memory cannot be built."
            ) from exc
    kwargs = build_memory_kwargs(
        config,
        storage,
        include_embedder=include_embedder,
        llm_class=llm_class,
        embedder_instance=embedder_instance,
        root_scope=root_scope,
        consolidation_threshold=consolidation_threshold,
    )
    return memory_class(**kwargs)
