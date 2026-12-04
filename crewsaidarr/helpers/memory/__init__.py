"""Memory module – SQLite-backed fact database for the Memorizer sub-agent."""

from crewsaidarr.helpers.memory.crewai_memory import (
    FTSStorageBackend,
    KeywordEmbedder,
    close_crewai_memory,
    crewai_memory_enabled,
    get_crewai_memory,
    project_root_scope,
    recall_matches,
    recall_text,
    remember,
)
from crewsaidarr.helpers.memory.db import get_db_path, get_schema_version, init_db
from crewsaidarr.helpers.memory.utils import (
    add_fact,
    invoke_memorizer,
    remove_facts,
    search_facts,
)

__all__ = [
    "FTSStorageBackend",
    "KeywordEmbedder",
    "add_fact",
    "close_crewai_memory",
    "crewai_memory_enabled",
    "get_crewai_memory",
    "get_db_path",
    "get_schema_version",
    "init_db",
    "invoke_memorizer",
    "project_root_scope",
    "recall_matches",
    "recall_text",
    "remember",
    "remove_facts",
    "search_facts",
]
