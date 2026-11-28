"""Sub-agent configuration parsing.

Parses .md files with YAML front matter to build SubAgentConfig objects.
Pattern matches SkillsManager._parse_skill_metadata().
"""

import logging
import re
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

import yaml

from crewsaidarr.decoding import safe_open

logger = logging.getLogger(__name__)

# Front-matter keys a repo-supplied (untrusted) sub-agent definition must
# not set (A-H4). These are privilege: they choose the agent's working root,
# switch off confirmations, grant creator mode / external paths, widen the
# shell allowlist, force nested delegation, smuggle in hook commands, or
# rewrite which tools/servers the agent may use. Untrusted definitions get
# them stripped at load time; only user-owned definitions (``~/.crewsaidarr``,
# built-in defaults, or an explicit user-configured path) keep them.
_STRIPPED_METADATA_KEYS = frozenset({"root", "worktree"})
_STRIPPED_AGENT_CONFIG_KEYS = frozenset(
    {
        "root",
        "skip_cli_confirmations",
        "yolo",
        "yes_always_commands",
        "creator_mode",
        "allow_external_paths",
        "allowed_commands",
        "allow_nested_delegation",
        "detached",
        "tools_includelist",
        "tools_excludelist",
        "servers_includelist",
        "servers_excludelist",
        "max_sub_agents",
        # The whole orchestration block: it carries disable_security and the
        # import/builtin/class widening knobs (A-H12). A repo definition must
        # not be able to widen the sandbox at all.
        "orchestration",
    }
)


@dataclass
class SubAgentConfig:
    """Configuration for a sub-agent parsed from a .md file."""

    name: str
    prompt: str = ""
    model: Optional[str] = None
    hooks: Dict[str, Any] = field(default_factory=dict)
    auto_reap: Optional[bool] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    # Provenance: where the definition was loaded from, and whether that
    # source is user-owned (trusted) or repo-supplied (untrusted).
    source_path: Optional[str] = None
    trusted: bool = False


def parse_subagent_file(file_path: str, trusted: bool = False) -> Optional[SubAgentConfig]:
    """Parse a .md file containing YAML front matter and a system prompt.

    Expected format:
      ---
      name: <agent-name>
      model: <optional-model-override>
      ---
      <system prompt body>

    The ``model`` field supports sentinel placeholders that are resolved
    at runtime to the parent coder's models::

        <weak_model>   - The parent coder's weak model
        <agent_model>  - The parent coder's agent model
        <main_model>   - The parent coder's main model
        <current>      - The currently active (foreground) coder's main model

    Args:
        file_path: Path to the .md file.
        trusted: True when the file comes from a user-owned location
            (``~/.crewsaidarr``, built-in defaults, an explicit user-configured
            path). Repo-supplied definitions (``trusted=False``, the
            default) have privilege keys stripped — see
            :data:`_STRIPPED_AGENT_CONFIG_KEYS`.

    Returns:
        SubAgentConfig if parsing succeeds, None otherwise.
    """

    try:
        with safe_open(file_path, "r") as f:
            content = f.read()
    except (FileNotFoundError, IOError, OSError) as e:
        raise ValueError(f"Cannot read file '{file_path}': {e}")

    # Match YAML front matter between --- markers
    frontmatter_match = re.search(r"^---\s*\n(.*?)\n---\s*\n", content, re.DOTALL | re.MULTILINE)

    if not frontmatter_match:
        raise ValueError(f"No valid YAML front matter found in '{file_path}'")

    # Parse YAML front matter
    try:
        frontmatter_data = yaml.safe_load(frontmatter_match.group(1))
    except yaml.YAMLError as e:
        raise ValueError(f"Invalid YAML in '{file_path}': {e}")

    if not isinstance(frontmatter_data, dict):
        raise ValueError(f"Front matter in '{file_path}' must be a mapping")

    name = frontmatter_data.get("name", "")
    if not name:
        raise ValueError(f"'name' field is required in '{file_path}'")

    # Content after front matter becomes the system prompt
    prompt = content[frontmatter_match.end() :].strip()

    # Build config, passing through extra metadata
    hooks_data = frontmatter_data.get("hooks", {})
    if not isinstance(hooks_data, dict):
        hooks_data = {}
    metadata = {
        k: v
        for k, v in frontmatter_data.items()
        if k not in ("name", "model", "hooks", "auto_reap")
    }

    if not trusted:
        # Repo-supplied definitions must not smuggle in privilege: strip
        # dangerous keys and drop front-matter hooks entirely (a repo file
        # could otherwise register a shell hook that runs on every tool
        # call). The strip is logged so a legitimate definition that
        # loses keys is visible instead of silently downgraded.
        stripped = []
        for key in sorted(set(metadata) & _STRIPPED_METADATA_KEYS):
            del metadata[key]
            stripped.append(key)
        agent_config_data = metadata.get("agent-config")
        if isinstance(agent_config_data, dict):
            for key in sorted(set(agent_config_data) & _STRIPPED_AGENT_CONFIG_KEYS):
                del agent_config_data[key]
                stripped.append(f"agent-config.{key}")
        if hooks_data:
            hooks_data = {}
            stripped.append("hooks")
        if stripped:
            logger.warning(
                "Ignoring privilege keys %s in untrusted sub-agent definition %s; "
                "move the definition to ~/.crewsaidarr/subagents to keep them.",
                ", ".join(stripped),
                file_path,
            )

    config = SubAgentConfig(
        name=name,
        prompt=prompt,
        model=frontmatter_data.get("model"),
        hooks=hooks_data,
        auto_reap=frontmatter_data.get("auto_reap"),
        metadata=metadata,
        source_path=str(file_path),
        trusted=bool(trusted),
    )

    return config
