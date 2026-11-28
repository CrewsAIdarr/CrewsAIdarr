"""Cross-instance scheduler for workflows.

An in-session async driver ticks, decides which workflows are due, and
dispatches them, coordinating multiple concurrently-running crewsaidarr instances
through a global SQLite DB (atomic slot claims + lease timeouts) so a
scheduled job never runs twice.

Exports are resolved lazily (PEP 562) to avoid importing asyncio/sqlite
services at package-import time.
"""

from typing import Any

_EXPORTS = {
    "SchedulerService": "crewsaidarr.helpers.scheduler.service",
    "SchedulerDB": "crewsaidarr.helpers.scheduler.db",
    "JobLease": "crewsaidarr.helpers.scheduler.lock",
    "parse_schedule": "crewsaidarr.helpers.scheduler.cron",
    "next_run": "crewsaidarr.helpers.scheduler.cron",
}

__all__ = sorted(_EXPORTS)


def __getattr__(name: str) -> Any:
    if name in _EXPORTS:
        import importlib

        return getattr(importlib.import_module(_EXPORTS[name]), name)

    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
