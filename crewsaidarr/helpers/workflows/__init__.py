"""Declarative workflows: optionally-scheduled prompt sequences on ``wf:`` agents.

A workflow run composes two existing mechanisms: workspace-style ``ws:``
sub-agent registration (generalized to a ``wf:`` prefix) and the CLI-33
per-coder prompt queue. Definitions live in YAML; see
:mod:`crewsaidarr.helpers.workflows.config`.

Exports are resolved lazily (PEP 562) so importing this package never drags in
the agents/hooks machinery at module-import time.
"""

from typing import Any

_EXPORTS = {
    "WorkflowConfig": "crewsaidarr.helpers.workflows.models",
    "TaskConfig": "crewsaidarr.helpers.workflows.models",
    "TaskResult": "crewsaidarr.helpers.workflows.models",
    "RunResult": "crewsaidarr.helpers.workflows.models",
    "load_workflows": "crewsaidarr.helpers.workflows.config",
    "validate_workflow_config": "crewsaidarr.helpers.workflows.config",
    "register_workflow_subagents": "crewsaidarr.helpers.workflows.subagents",
    "execute_workflow": "crewsaidarr.helpers.workflows.runner",
}

__all__ = sorted(_EXPORTS)


def __getattr__(name: str) -> Any:
    if name in _EXPORTS:
        import importlib

        return getattr(importlib.import_module(_EXPORTS[name]), name)

    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
