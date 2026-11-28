"""Settings display with secret redaction (B-H2).

The old ``scrub_sensitive_info`` only redacted ``openai_api_key`` /
``anthropic_api_key``. ``format_settings`` then printed every other
credential in full: ``--api-key provider=<key>``, ``--set-env`` values,
``mcp_servers`` JSON (which can embed ``env``/``headers`` tokens), and any
``CREWSAIDARR_*`` variable whose name did not contain ``API_KEY`` — including
``CREWSAIDARR_SESSION_KEY`` (the session-encryption key).

This module now collects every secret the settings could print — from the
parsed args, from the registered ``key_detection`` list, and from the
environment — and redacts them all, showing at most the last 4 characters.
Secret-*named* args are never printed in full, and ``mcp_servers`` JSON is
redacted structurally (``env``/``headers`` values) instead of as text.
"""

import json
import os

from crewsaidarr.helpers.key_detection import get_api_keys

#: Substrings (case-insensitive) that mark a name as credential-bearing.
_SECRET_NAME_MARKERS = (
    "api_key",
    "apikey",
    "api-key",
    "token",
    "secret",
    "password",
    "passwd",
    "credential",
    "session_key",
    "auth",
)

#: Arg names whose values are credentials or credential containers and must
#: never be printed verbatim, even when the value itself is not recognised
#: as a registered secret.
_SECRET_ARG_NAMES = frozenset(
    {
        "openai_api_key",
        "anthropic_api_key",
        "api_key",
        "set_env",
        "mcp_servers",
        "session_key",
    }
)


def _is_secret_name(name) -> bool:
    lowered = str(name).lower()
    return any(marker in lowered for marker in _SECRET_NAME_MARKERS)


def _last4(value: str) -> str:
    if len(value) >= 4:
        return f"...{value[-4:]}"
    return "<redacted>"


def _collect_secrets(args) -> list:
    """Gather every secret value the settings output could contain."""
    secrets = list(get_api_keys())

    def _add(value):
        if isinstance(value, str) and len(value) >= 4:
            secrets.append(value)

    for name in ("openai_api_key", "anthropic_api_key"):
        _add(getattr(args, name, None))

    # --api-key provider=<key>: the key part is the secret.
    for entry in getattr(args, "api_key", None) or []:
        if isinstance(entry, str) and "=" in entry:
            _add(entry.split("=", 1)[1].strip())

    # --set-env NAME=value: secret-named entries carry secrets.
    for entry in getattr(args, "set_env", None) or []:
        if isinstance(entry, str) and "=" in entry:
            entry_name, entry_value = entry.split("=", 1)
            if _is_secret_name(entry_name):
                _add(entry_value.strip())

    # mcp_servers JSON: any value under env/headers, or under a
    # credential-named key, is a secret.
    for value in _mcp_server_secrets(getattr(args, "mcp_servers", None)):
        _add(value)

    # CREWSAIDARR_* env vars whose names are credential-bearing.
    for env_var, env_val in os.environ.items():
        if env_var.startswith("CREWSAIDARR_") and _is_secret_name(env_var):
            _add(env_val)

    # Longest first so a secret nested inside a longer string still wins.
    return sorted(set(secrets), key=lambda item: (-len(item), item))


def _mcp_server_secrets(mcp_servers) -> list:
    """Extract credential values from an mcp_servers config (JSON or dict)."""
    if not mcp_servers:
        return []
    if isinstance(mcp_servers, str):
        try:
            config = json.loads(mcp_servers)
        except (json.JSONDecodeError, TypeError):
            return []
    elif isinstance(mcp_servers, dict):
        config = mcp_servers
    else:
        return []

    found = []

    def _walk(node, credential_context=False):
        if isinstance(node, dict):
            for key, value in node.items():
                _walk(
                    value,
                    credential_context or key in ("env", "headers") or _is_secret_name(key),
                )
        elif isinstance(node, list):
            for item in node:
                _walk(item, credential_context)
        elif isinstance(node, str) and credential_context and len(node) >= 4:
            found.append(node)

    _walk(config)
    return found


def _redact_mcp_servers(mcp_servers):
    """Render mcp_servers JSON with credential values replaced."""
    if not mcp_servers:
        return mcp_servers
    if isinstance(mcp_servers, str):
        try:
            config = json.loads(mcp_servers)
        except (json.JSONDecodeError, TypeError):
            return "<redacted>"
        redacted = _redact_mcp_node(config)
        return json.dumps(redacted)
    if isinstance(mcp_servers, dict):
        return json.dumps(_redact_mcp_node(mcp_servers))
    return "<redacted>"


def _redact_mcp_node(node, credential_context=False):
    if isinstance(node, dict):
        return {
            key: _redact_mcp_node(
                value,
                credential_context or key in ("env", "headers") or _is_secret_name(key),
            )
            for key, value in node.items()
        }
    if isinstance(node, list):
        return [_redact_mcp_node(item, credential_context) for item in node]
    if isinstance(node, str) and credential_context:
        return _last4(node)
    return node


def _redact_text(text, secrets) -> str:
    if not text:
        return text
    for secret in secrets:
        if secret and secret in text:
            text = text.replace(secret, _last4(secret))
    return text


def scrub_sensitive_info(args, text):
    """Replace every known secret in ``text`` with its last-4 form.

    Kept for the existing callers (``format_settings`` and the ``cmd_line``
    log in ``main``); it now covers all credential sources, not just the
    two provider keys.
    """
    if not text:
        return text
    return _redact_text(str(text), _collect_secrets(args))


def format_settings(parser, args):
    secrets = _collect_secrets(args)
    show = _redact_text(parser.format_values(), secrets)
    # clean up the headings for consistency w/ new lines
    heading_env = "Environment Variables:"
    heading_defaults = "Defaults:"
    if heading_env in show:
        show = show.replace(heading_env, "\n" + heading_env)
        show = show.replace(heading_defaults, "\n" + heading_defaults)
    show += "\n"
    show += "Option settings:\n"
    for arg, val in sorted(vars(args).items()):
        if not val:
            show += f"  - {arg}: {val}\n"  # noqa: E221
            continue
        if arg == "mcp_servers":
            show += f"  - {arg}: {_redact_mcp_servers(val)}\n"  # noqa: E221
        elif arg == "set_env":
            entries = []
            for entry in val if isinstance(val, list) else [val]:
                if isinstance(entry, str) and "=" in entry:
                    entry_name, entry_value = entry.split("=", 1)
                    if _is_secret_name(entry_name):
                        entries.append(f"{entry_name.strip()}=<{_last4(entry_value.strip())}>")
                    else:
                        entries.append(entry)
                else:
                    entries.append(str(entry))
            show += f"  - {arg}: {entries}\n"  # noqa: E221
        elif arg in _SECRET_ARG_NAMES or _is_secret_name(arg):
            show += f"  - {arg}: {_last4(str(val))}\n"  # noqa: E221
        else:
            show += f"  - {arg}: {_redact_text(str(val), secrets)}\n"  # noqa: E221
    # Add environment variables that start with CREWSAIDARR_
    show += "\nEnvironment variables:\n"
    for env_var, env_val in sorted(os.environ.items()):
        if env_var.startswith("CREWSAIDARR_"):
            # Scrub sensitive env vars if needed
            if _is_secret_name(env_var) and env_val:
                env_val = _last4(env_val)
            else:
                env_val = _redact_text(env_val, secrets)
            show += f"  - {env_var}: {env_val}\n"
    return show
