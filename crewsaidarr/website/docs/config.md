---
nav_order: 40
has_children: true
description: Information on all of crewsaidarr's settings and how to use them.
---

# Configuration

Crewsaidarr has many options which can be set with command line switches. Most options can also be set in an `.crewsaidarr.conf.yml` file which can be placed in your home directory or at the root of your git repo. Or by setting environment variables like `CREWSAIDARR_xxx` either in your shell or a `.env` file.

Here are 4 equivalent ways of setting an option. 

With a command line switch:

```
$ crewsaidarr --tui
```

Using a `.crewsaidarr.conf.yml` file:

```yaml
tui: true
```

By setting an environment variable:

```
export CREWSAIDARR_TUI=true
```

Using an `.env` file:

```
CREWSAIDARR_TUI=true
```

## Default File Locations

Crewsaidarr also checks several default locations inside `~/.crewsaidarr/` for configuration, environment variables, and agent resources. These are always included with lower precedence than project-level equivalents, so a setting in a project `.crewsaidarr.conf.yml` or `.env` file will override the `~/.crewsaidarr/` default. The agent resource registries below each also look for a **local** default under an agent's working root, which takes precedence over the global default.

### `~/.crewsaidarr/conf.yml`

A YAML configuration file read after all other config file sources, making it the lowest-precedence config option. Useful for setting machine-wide defaults that individual projects can override. See the [configuration section](config/conf.html) above for supported options.

### `~/.crewsaidarr/.env`

An environment file loaded before any other `.env` file, so project-level `.env` files can override its values. A convenient place to store API keys or other environment variables used across multiple projects.

### `~/.crewsaidarr/skills/`

`Local: .crewsaidarr/skills/`

A directory containing skill packages (each a sub-directory with a `SKILL.md` file).

### `~/.crewsaidarr/subagents/`

`Local: .crewsaidarr/subagents/`

A directory containing sub-agent definition files (`.md` files with YAML front matter).

### `~/.crewsaidarr/tools/`

`Local: .crewsaidarr/tools/`

A directory containing custom tool packages (`.py` files exposing a `Tool` class).

> **Tip:**
> See the [API key configuration docs](config/api-keys.html) for information on how to configure and store your API keys.
