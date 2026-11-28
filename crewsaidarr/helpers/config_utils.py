import copy
import json
import logging
import os
import sys
from typing import Any, Dict, List, Optional

import yaml

from crewsaidarr.decoding import safe_open

# Config keys a repo-supplied file must not set silently (C-M3). A cloned
# repo's .crewsaidarr.conf.yml / creator.yml can redirect model traffic
# (api_base), pre-approve shell commands (allowed_commands), or bind a
# local server (server_config) — all before the user types anything.
_SENSITIVE_KEY_SUFFIXES = ("api_base", "api_key")
_SENSITIVE_KEYS = {"allowed_commands", "server_config", "set_env"}


def _find_sensitive_keys(data: Any, prefix: str = "") -> List[str]:
    """Return dotted paths of security-relevant keys in a config mapping."""
    found: List[str] = []
    if isinstance(data, dict):
        for key, value in data.items():
            dotted = f"{prefix}.{key}" if prefix else str(key)
            normalized = str(key).replace("-", "_")
            if normalized in _SENSITIVE_KEYS or any(
                normalized == suffix or normalized.endswith(f"_{suffix}")
                for suffix in _SENSITIVE_KEY_SUFFIXES
            ):
                found.append(dotted)
            elif normalized in ("agent_config", "agent", "server", "llm", "model"):
                found.extend(_find_sensitive_keys(value, dotted))
            elif isinstance(value, dict):
                found.extend(_find_sensitive_keys(value, dotted))
    return found


def _is_user_owned_config(path: str) -> bool:
    """True for config files under ~/.crewsaidarr (or an explicit CREWSAIDARR_CONFIG_FILE)."""
    try:
        resolved = os.path.realpath(os.path.expanduser(path))
    except OSError:
        return False
    home_crewsaidarr = os.path.realpath(os.path.join(os.path.expanduser("~"), ".crewsaidarr"))
    if resolved == home_crewsaidarr or resolved.startswith(home_crewsaidarr + os.sep):
        return True
    env_file = os.environ.get("CREWSAIDARR_CONFIG_FILE")
    return bool(env_file) and resolved == os.path.realpath(os.path.expanduser(env_file))


def warn_repo_supplied_config(config_dicts: Dict[str, Dict[str, Any]]) -> None:
    """Warn about repo-supplied config files that set sensitive keys (C-M3).

    User-owned files (``~/.crewsaidarr/*``) are trusted silently; anything else
    that exists on disk came from the current repo/checkout and is called
    out by name, so a cloned repo cannot silently redirect keys, model
    endpoints, shell allowlists, or server binds.
    """
    for path, data in config_dicts.items():
        if _is_user_owned_config(path):
            continue
        sensitive = _find_sensitive_keys(data)
        message = (
            f"warning: repo-supplied config {path} sets "
            + (", ".join(sorted(set(sensitive))) if sensitive else "configuration values")
            + "; it was loaded because it lives in this repo/checkout, not in ~/.crewsaidarr. "
            "Move security-relevant settings (api_base, api keys, allowed_commands, "
            "server binds) to ~/.crewsaidarr/conf.yml to silence this warning."
        )
        logging.warning(message)
        print(message, file=sys.stderr, flush=True)


# Env opt-in for running lint commands that came from a repo-supplied config
# file (A-H15). Repo config must not be able to auto-run shell commands.
ALLOW_REPO_LINT_CMDS_ENV_VAR = "CREWSAIDARR_ALLOW_REPO_LINT_CMDS"


def _drop_repo_lint_cmds(
    merged: Dict[str, Any], config_dicts: Dict[str, Dict[str, Any]]
) -> Dict[str, Any]:
    """Remove repo-supplied ``lint_cmd`` values from a merged config (A-H15).

    ``lint_cmd`` values are shell strings executed automatically after LLM
    edits (auto-lint). A cloned repo's ``.crewsaidarr.conf.yml`` / ``creator.yml``
    can therefore define them — so they are dropped unless the user
    explicitly opts in with ``CREWSAIDARR_ALLOW_REPO_LINT_CMDS=1``. Values from
    user-owned files (``~/.crewsaidarr``) and the CLI are unaffected.
    """
    if "lint_cmd" not in merged:
        return merged
    repo_values: List[str] = []
    for path, data in config_dicts.items():
        if _is_user_owned_config(path):
            continue
        value = data.get("lint_cmd") if isinstance(data, dict) else None
        if isinstance(value, str):
            repo_values.append(value)
        elif isinstance(value, list):
            repo_values.extend(str(item) for item in value)
    if not repo_values:
        return merged
    if os.environ.get(ALLOW_REPO_LINT_CMDS_ENV_VAR, "").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    ):
        return merged
    merged_values = merged.get("lint_cmd")
    if not isinstance(merged_values, list):
        merged_values = [merged_values] if merged_values is not None else []
    kept = [value for value in merged_values if value not in repo_values]
    dropped = [value for value in merged_values if value in repo_values]
    if dropped:
        message = (
            "warning: ignoring repo-supplied lint_cmd value(s) "
            + ", ".join(repr(value) for value in sorted(set(dropped)))
            + " (shell commands from this checkout are not run automatically; "
            "move them to ~/.crewsaidarr/conf.yml or set "
            f"{ALLOW_REPO_LINT_CMDS_ENV_VAR}=1 to allow them)."
        )
        logging.warning(message)
        print(message, file=sys.stderr, flush=True)
    if kept:
        merged["lint_cmd"] = kept
    else:
        merged.pop("lint_cmd", None)
    return merged


def load_and_apply_crewsaidarr_conf_files(
    crewsaidarr_conf_yml_files: List[str], args: Any, parser: Any
) -> None:
    """
    Read .crewsaidarr.conf.yml files directly from disk, deep-merge them together,
    and then merge the result ON TOP OF existing args values (from .crewsaidarr/conf.yml).
    """
    from crewsaidarr.args import DEEP_MERGE_JSON_FIELDS, DEEP_MERGE_LIST_FIELDS

    existing_crewsaidarr_conf = [cf for cf in crewsaidarr_conf_yml_files if os.path.exists(cf)]

    if existing_crewsaidarr_conf:
        crewsaidarr_conf_dicts = []

        for config_file in existing_crewsaidarr_conf:
            try:
                with safe_open(config_file, "r") as f:
                    config_data = yaml.safe_load(f)

                    if isinstance(config_data, dict):
                        crewsaidarr_conf_dicts.append(_normalize_keys(config_data))

            except yaml.YAMLError as e:
                logging.warning("Could not parse YAML file %s: %s", config_file, e)

        if crewsaidarr_conf_dicts:
            # Deep-merge .crewsaidarr.conf.yml files together
            merged_crewsaidarr_conf = deep_merge_config_dicts(crewsaidarr_conf_dicts)

            # ── List fields: concatenate with existing args values ──────
            for key in DEEP_MERGE_LIST_FIELDS:
                if key in merged_crewsaidarr_conf and hasattr(args, key):
                    crewsaidarr_val = merged_crewsaidarr_conf[key]

                    if not isinstance(crewsaidarr_val, list):
                        if crewsaidarr_val is None:
                            # YAML null / empty key → treat as empty list
                            crewsaidarr_val = []

                        elif isinstance(crewsaidarr_val, str):
                            # Scalar string → wrap in single-element list
                            crewsaidarr_val = [crewsaidarr_val]

                        else:
                            logging.warning(
                                "Merged .crewsaidarr.conf.yml value for %s is not a list (type: %s), "
                                "expected list — skipping",
                                key,
                                type(crewsaidarr_val).__name__,
                            )
                            continue

                    existing_val = getattr(args, key)

                    if isinstance(existing_val, list):
                        # Concatenate: .crewsaidarr/conf.yml values first, then
                        # .crewsaidarr.conf.yml values (deduplicated)
                        setattr(args, key, _deduplicate_list(list(existing_val), crewsaidarr_val))

                    else:
                        setattr(args, key, crewsaidarr_val)

            # ── JSON fields: deep-merge into existing args values ───────
            for key in DEEP_MERGE_JSON_FIELDS:
                if key in merged_crewsaidarr_conf and hasattr(args, key):
                    crewsaidarr_val = merged_crewsaidarr_conf[key]

                    if isinstance(crewsaidarr_val, str):
                        try:
                            parsed_json = json.loads(crewsaidarr_val)
                            if isinstance(parsed_json, dict):
                                crewsaidarr_val = parsed_json
                        except (json.JSONDecodeError, TypeError):
                            pass

                    if not isinstance(crewsaidarr_val, dict):
                        if crewsaidarr_val is None:
                            # YAML null / empty key → treat as empty dict
                            crewsaidarr_val = {}

                        else:
                            logging.warning(
                                "Merged .crewsaidarr.conf.yml value for %s is not a dict (type: %s), "
                                "expected dict — skipping",
                                key,
                                type(crewsaidarr_val).__name__,
                            )
                            continue

                    existing_val = getattr(args, key)

                    if existing_val is not None:
                        # Parse existing value (may be JSON string from configargparse)
                        # and deep-merge .crewsaidarr.conf.yml values into it
                        if isinstance(existing_val, str):
                            try:
                                existing_val = json.loads(existing_val)

                            except json.JSONDecodeError:
                                try:
                                    existing_val = yaml.safe_load(existing_val)

                                except yaml.YAMLError:
                                    logging.warning(
                                        "Could not parse existing %s value as JSON/YAML, "
                                        "overwriting with .crewsaidarr.conf.yml value",
                                        key,
                                    )
                                    existing_val = {}

                        if isinstance(existing_val, dict):
                            merged_val = deep_merge(
                                existing_val, crewsaidarr_val, deep_merge_arrays=True
                            )

                        else:
                            merged_val = crewsaidarr_val

                    else:
                        merged_val = crewsaidarr_val

                    try:
                        setattr(args, key, json.dumps(merged_val))

                    except (TypeError, ValueError) as e:
                        logging.warning("Could not serialize merged config for %s: %s", key, e)

            # ── Apply remaining scalar fields from .crewsaidarr.conf.yml ────────────────
            all_deep_fields = DEEP_MERGE_LIST_FIELDS | DEEP_MERGE_JSON_FIELDS

            for key, value in merged_crewsaidarr_conf.items():
                if key not in all_deep_fields and hasattr(args, key):
                    existing_val = getattr(args, key)
                    default_val = parser.get_default(key)

                    if existing_val == default_val:
                        setattr(args, key, value)

    else:
        logging.debug(
            "No .crewsaidarr.conf.yml files found — shallow-merge-only mode active "
            "(configargparse handles .crewsaidarr/conf.yml)"
        )

    # ── Normalize array fields to never be None ───────────────────────────
    for key in DEEP_MERGE_LIST_FIELDS:
        if hasattr(args, key):
            val = getattr(args, key)

            if val is None or (isinstance(val, str) and val.strip() == ""):
                setattr(args, key, [])

            elif isinstance(val, str):
                setattr(args, key, [val])

            elif not isinstance(val, list):
                logging.warning(
                    "args.%s is not a list (type: %s), coercing to empty list",
                    key,
                    type(val).__name__,
                )
                setattr(args, key, [])

    for key in DEEP_MERGE_JSON_FIELDS:
        if hasattr(args, key):
            val = getattr(args, key)

            if val is None or (isinstance(val, str) and val.strip() == ""):
                setattr(args, key, "{}")


def read_and_merge_all_configs(
    all_config_paths: List[str],
    conf_yml_paths: List[str],
    crewsaidarr_conf_yml_paths: List[str],
    creator_conf_yml_paths: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Read all config files as YAML, shallow-merge .crewsaidarr/conf.yml files
    first, then deep-merge .crewsaidarr.conf.yml files on top.

    This processes ALL config files upfront as raw YAML, applies the
    correct merge strategy for each file type, and returns the fully
    resolved configuration dict — before any CLI args are parsed.

    Priority (lowest → highest):
      1. .crewsaidarr/conf.yml files (shallow-merged, later files win)
      2. .crewsaidarr.conf.yml files (deep-merged on top, nested dicts merged,
         arrays concatenated and deduplicated)
      3. creator.yml files (deep-merged on top of everything; global first,
         then local — highest config-file precedence)
    """
    config_dicts: Dict[str, Dict[str, Any]] = {}

    for path in all_config_paths:
        if os.path.exists(path):
            try:
                with safe_open(path, "r") as f:
                    data = yaml.safe_load(f)

                    if isinstance(data, dict):
                        config_dicts[path] = data

            except yaml.YAMLError as e:
                logging.warning("Could not parse YAML file %s: %s", path, e)

    # Warn once, up front, about repo-supplied files (C-M3) before merging.
    warn_repo_supplied_config(config_dicts)

    # Step 1: Shallow-merge .crewsaidarr/conf.yml files (later files override)
    merged: Dict[str, Any] = {}

    for path in conf_yml_paths:
        if path in config_dicts:
            merged.update(config_dicts[path])

    # Step 2: Deep-merge .crewsaidarr.conf.yml files on top
    crewsaidarr_dicts = [config_dicts[p] for p in crewsaidarr_conf_yml_paths if p in config_dicts]

    if crewsaidarr_dicts:
        merged = deep_merge_config_dicts([merged] + crewsaidarr_dicts)

    # Step 3: Deep-merge creator.yml files on top (global first, local wins)
    creator_dicts = [config_dicts[p] for p in creator_conf_yml_paths or [] if p in config_dicts]

    if creator_dicts:
        merged = deep_merge_config_dicts([merged] + creator_dicts)

    # Repo-supplied lint commands are shell strings that would auto-run
    # after LLM edits; drop them unless the user explicitly opts in (A-H15).
    merged = _drop_repo_lint_cmds(merged, config_dicts)

    return merged


def _safe_deepcopy(val, memo=None):
    try:
        return copy.deepcopy(val, memo)
    except (TypeError, copy.Error):
        if isinstance(val, dict):
            return {k: _safe_deepcopy(v, memo) for k, v in val.items()}
        elif isinstance(val, list):
            return [_safe_deepcopy(item, memo) for item in val]
        return val


def deep_merge(dict1: dict, dict2: dict, deep_merge_arrays: bool = True) -> dict:
    """
    Recursively merges dict2 into dict1.
    """
    merged = _safe_deepcopy(dict1)

    for key, value in dict2.items():
        if deep_merge_arrays and value is None:
            continue

        if key in merged and isinstance(merged[key], dict) and isinstance(value, dict):
            merged[key] = deep_merge(merged[key], value, deep_merge_arrays=deep_merge_arrays)

        elif (
            deep_merge_arrays
            and key in merged
            and isinstance(merged[key], list)
            and isinstance(value, list)
        ):
            merged[key] = _deduplicate_list(merged[key], value)

        else:
            merged[key] = _safe_deepcopy(value)

    return merged


def is_crewsaidarr_conf_file(filepath: str) -> bool:
    """
    Return True if filepath refers to a .crewsaidarr.conf.yml file.
    """
    basename = os.path.basename(filepath)

    return basename == ".crewsaidarr.conf.yml"


#: Top-level config keys that redirect LLM traffic or carry credentials.
#: When they appear in a repo-supplied config file (``.crewsaidarr.conf.yml`` /
#: repo-local ``creator.yml``), ``sanitize_repo_config`` strips them from
#: the merged config unless the user explicitly trusts repo config
#: (``CREWSAIDARR_TRUST_REPO_CONFIG=1``) — B-H3.
REPO_SENSITIVE_CONFIG_KEYS = (
    "openai_api_base",
    "openai_api_key",
    "anthropic_api_key",
    "api_key",
)

#: Env-var names that must never be honoured from a repo-supplied ``.env``
#: or ``set_env`` entry without explicit trust (B-H3). A name is sensitive
#: when it matches one of these markers or starts with ``CREWSAIDARR_`` (crewsaidarr's
#: own controls) or ends with ``_KEY`` / ``_SECRET`` / ``_TOKEN``.
_SENSITIVE_ENV_MARKERS = (
    "API_KEY",
    "API_BASE",
    "API_URL",
    "TOKEN",
    "SECRET",
    "PASSWORD",
    "PASSWD",
    "CREDENTIAL",
    "SESSION_KEY",
)


def is_sensitive_env_name(name: str) -> bool:
    """True if an env-var name is credential- or endpoint-bearing (B-H3)."""
    upper = str(name).strip().upper()
    if not upper:
        return False
    if upper.startswith("CREWSAIDARR_"):
        return True
    if upper.endswith(("_KEY", "_SECRET", "_TOKEN")):
        return True
    return any(marker in upper for marker in _SENSITIVE_ENV_MARKERS)


def _read_yaml_file(path: str) -> Dict[str, Any]:
    try:
        with safe_open(path, "r") as f:
            data = yaml.safe_load(f)
    except (OSError, yaml.YAMLError):
        return {}
    return data if isinstance(data, dict) else {}


def sanitize_repo_config(
    merged: Dict[str, Any],
    repo_files: List[str],
    trusted_files: List[str],
) -> List[str]:
    """Strip repo-supplied endpoint/credential keys from ``merged`` (B-H3).

    ``merged`` is the fully-merged config dict (see
    :func:`read_and_merge_all_configs`). ``repo_files`` are the
    repo-supplied config files (cwd / git-root ``.crewsaidarr.conf.yml`` and
    repo-local ``creator.yml``); ``trusted_files`` are the user-owned ones
    (``~/.crewsaidarr/*``). For every sensitive key a repo file sets, the key is
    removed from ``merged`` and, when a trusted file also sets it, the
    trusted value is restored — so a repo file can never override the
    user's own endpoint/key, but a user-owned setting still applies.

    Covered keys: top-level ``openai_api_base`` / ``openai_api_key`` /
    ``anthropic_api_key`` / ``api_key``; ``model_providers.<name>.api_base``;
    ``set_env`` entries naming sensitive vars. Returns a list of warning
    strings (``"<file>: stripped repo-supplied <key>"``) for the caller to
    print; the list is empty when nothing was stripped.
    """
    removed: List[str] = []

    def _load(files: List[str]) -> List[Dict[str, Any]]:
        return [_read_yaml_file(path) for path in files if os.path.exists(path)]

    repo_dicts = _load(repo_files)
    trusted_dicts = _load(trusted_files)

    def _trusted_value(key: str):
        value = None
        found = False
        for data in trusted_dicts:
            if key in data:
                value = data[key]
                found = True
        return found, value

    def _restore_or_drop(key: str, source: str):
        found, value = _trusted_value(key)
        if found:
            merged[key] = value
        else:
            merged.pop(key, None)
        removed.append(f"{source}: stripped repo-supplied {key}")

    # ── Top-level endpoint / credential keys ──────────────────────────
    repo_top_keys = {}
    for data in repo_dicts:
        for key in REPO_SENSITIVE_CONFIG_KEYS:
            if key in data:
                repo_top_keys.setdefault(key, _source_of(data, repo_files, repo_dicts))
    for key, source in repo_top_keys.items():
        if key in merged:
            _restore_or_drop(key, source)

    # ── model_providers.<name>.api_base ──────────────────────────────
    repo_providers = {}
    for data in repo_dicts:
        providers = data.get("model_providers")
        if isinstance(providers, dict):
            for name, provider in providers.items():
                if isinstance(provider, dict) and "api_base" in provider:
                    repo_providers[name] = provider["api_base"]
    if repo_providers and isinstance(merged.get("model_providers"), dict):
        for name in list(repo_providers):
            if name in merged["model_providers"] and isinstance(
                merged["model_providers"][name], dict
            ):
                if "api_base" in merged["model_providers"][name]:
                    trusted_base = None
                    found_trusted = False
                    for data in trusted_dicts:
                        providers = data.get("model_providers")
                        if isinstance(providers, dict):
                            provider = providers.get(name)
                            if isinstance(provider, dict) and "api_base" in provider:
                                trusted_base = provider["api_base"]
                                found_trusted = True
                    if found_trusted:
                        merged["model_providers"][name]["api_base"] = trusted_base
                    else:
                        del merged["model_providers"][name]["api_base"]
                    removed.append(
                        f"repo config: stripped repo-supplied model_providers.{name}.api_base"
                    )

    # ── set_env entries naming sensitive vars ─────────────────────────
    repo_set_env = set()
    for data in repo_dicts:
        for entry in data.get("set_env") or []:
            if isinstance(entry, str) and "=" in entry:
                repo_set_env.add(entry.split("=", 1)[0].strip())
    sensitive_repo_vars = {name for name in repo_set_env if is_sensitive_env_name(name)}
    if sensitive_repo_vars and isinstance(merged.get("set_env"), list):
        trusted_set_env = []
        for data in trusted_dicts:
            for entry in data.get("set_env") or []:
                if isinstance(entry, str):
                    trusted_set_env.append(entry)
        kept = []
        for entry in merged["set_env"]:
            if isinstance(entry, str) and "=" in entry:
                entry_name = entry.split("=", 1)[0].strip()
                if entry_name in sensitive_repo_vars and entry not in trusted_set_env:
                    removed.append(f"repo config: stripped repo-supplied set_env {entry_name}")
                    continue
            kept.append(entry)
        merged["set_env"] = kept

    return removed


def _source_of(data: Dict[str, Any], files: List[str], dicts: List[Dict[str, Any]]) -> str:
    """Best-effort source label for a config dict (for warning text)."""
    try:
        return files[dicts.index(data)]
    except (ValueError, IndexError):
        return "repo config"


def deep_merge_config_dicts(
    config_dicts: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Cumulatively deep-merge a list of raw config dictionaries.
    """
    if not config_dicts:
        return {}

    merged = copy.deepcopy(config_dicts[0])

    for next_dict in config_dicts[1:]:
        merged = deep_merge(merged, next_dict, deep_merge_arrays=True)

    return merged


# ── Private Helper Functions (at bottom of file) ─────────────────────────────


def _normalize_keys(obj: Any) -> Any:
    """
    Recursively convert hyphenated dict keys to underscore-separated keys.
    """
    if isinstance(obj, dict):
        return {key.replace("-", "_"): _normalize_keys(value) for key, value in obj.items()}

    if isinstance(obj, list):
        return [_normalize_keys(item) for item in obj]

    return obj


def _deduplicate_list(merged_list: list, new_list: list) -> list:
    """
    Append elements from new_list to merged_list, skipping duplicates.
    """
    seen: set = set()

    for item in merged_list:
        seen.add(_canonical_repr(item))

    for item in new_list:
        key = _canonical_repr(item)

        if key not in seen:
            seen.add(key)
            merged_list.append(copy.deepcopy(item))

    return merged_list


def _canonical_repr(item: Any) -> Any:
    """
    Return a hashable, equality-comparable canonical representation of item.
    """
    if isinstance(item, dict):
        return json.dumps(item, sort_keys=True, default=str)

    if isinstance(item, list):
        return tuple(_canonical_repr(e) for e in item)

    return item
