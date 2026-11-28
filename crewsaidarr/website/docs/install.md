---
title: Installation
has_children: true
nav_order: 20
description: How to install and get started pair programming with crewsaidarr.
---

# Installation

## Verified install (recommended)

Download the installer and its published checksum, verify the checksum, then run it. The checksum file is generated from the exact bytes published on this site when the site is built.

#### Linux & Mac

```bash
curl -LsSf -O https://crewsaidarr.github.io/CrewsAIdarr/install.sh -O https://crewsaidarr.github.io/CrewsAIdarr/install.sh.sha256
sha256sum -c install.sh.sha256
sh install.sh
```

#### Windows

```powershell
Invoke-WebRequest -Uri https://crewsaidarr.github.io/CrewsAIdarr/install.ps1 -OutFile install.ps1
Invoke-WebRequest -Uri https://crewsaidarr.github.io/CrewsAIdarr/install.ps1.sha256 -OutFile install.ps1.sha256
if ((Get-FileHash install.ps1 -Algorithm SHA256).Hash -ne (Get-Content install.ps1.sha256).Split()[0]) { throw "checksum mismatch" }
powershell -ExecutionPolicy ByPass -File .\install.ps1
```

Note: the checksum file is served from the same origin as the installer, so it proves the download is intact and matches the published release, but it cannot prove anything if crewsaidarr.github.io/CrewsAIdarr itself is compromised. A detached signature is planned as a follow-up; until then, prefer installing a pinned release from PyPI (below) if you need an install you can verify against an independent source.

## Quick one-liners (unverified)

These download and execute the installer in one step, without checking it first. Prefer the verified install above.

#### Linux & Mac

Use curl to download the script and execute it with sh:

```bash
curl -LsSf https://crewsaidarr.github.io/CrewsAIdarr/install.sh | sh
```

If your system doesn't have curl, you can use wget:

```bash
wget -qO- https://crewsaidarr.github.io/CrewsAIdarr/install.sh | sh
```

#### Windows

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://crewsaidarr.github.io/CrewsAIdarr/install.ps1 | iex"
```

## Desktop app

The `ce-underscore` application wraps crewsaidarr in a native window and drives it over the Agent Client Protocol. Installers are built from the same release tag as the CLI, so the app version matches the tag, and the crewsaidarr runtime it installs on first launch is pinned to that same version (for example `v0.1.0`).

| Platform | Installer |
| --- | --- |
| Windows (x64) | [ce-underscore-windows-x64-setup.exe](https://github.com/CrewsAIdarr/CrewsAIdarr/releases/latest/download/ce-underscore-windows-x64-setup.exe) |
| macOS (Apple Silicon) | [ce-underscore-macos-arm64.dmg](https://github.com/CrewsAIdarr/CrewsAIdarr/releases/latest/download/ce-underscore-macos-arm64.dmg) |
| Linux (x64) | [AppImage](https://github.com/CrewsAIdarr/CrewsAIdarr/releases/latest/download/ce-underscore-linux-x64.AppImage) · [deb](https://github.com/CrewsAIdarr/CrewsAIdarr/releases/latest/download/ce-underscore-linux-x64.deb) · [rpm](https://github.com/CrewsAIdarr/CrewsAIdarr/releases/latest/download/ce-underscore-linux-x64.rpm) |

See [all releases and binaries](https://github.com/CrewsAIdarr/CrewsAIdarr/releases) for older versions. Windows release artifacts (the `ce-underscore.exe` application and the NSIS installer) are Authenticode-signed; see the [code signing policy](https://github.com/CrewsAIdarr/CrewsAIdarr/blob/main/CODE_SIGNING_POLICY.md).

## Install with uv

You can install crewsaidarr with uv:

```bash
uv tool install --native-tls --python python3.12 crewsaidarr==0.1.0
```

This will install crewsaidarr in its own isolated environment. If needed, uv will automatically install a separate python 3.12 to use with crewsaidarr (crewsaidarr supports Python 3.10-3.14).

Also see the [docs on other methods for installing uv itself](https://docs.astral.sh/uv/getting-started/installation/).

## Install with pipx

You can install crewsaidarr with pipx:

```bash
python -m pip install pipx  # If you need to install pipx
pipx install crewsaidarr==0.1.0
```

You can use pipx to install crewsaidarr with python versions 3.10-3.14.

Also see the [docs on other methods for installing pipx itself](https://pipx.pypa.io/stable/installation/).

## Other install methods

You can install crewsaidarr with the methods described below, but one of the above methods is usually safer.

#### Install with pip

If you install with pip, you should consider using a [virtual environment](https://docs.python.org/3/library/venv.html) to keep crewsaidarr's dependencies separated.

You can use pip to install crewsaidarr with python versions 3.10-3.14.

```bash
pip install crewsaidarr==0.1.0
```

or

```bash
uv pip install --native-tls crewsaidarr==0.1.0
```

## Verify the install

After installing, confirm you got the right package — the `crewsaidarr`
distribution, version `0.1.0`:

```bash
pip show crewsaidarr
```

`pip show` should report `Name: crewsaidarr` with `Version: 0.1.0`. If it
reports a different distribution name, you installed the wrong package —
uninstall it and reinstall with one of the pinned commands above.

(If you installed with `uv tool install`, `pip show` may not see the isolated
tool environment; use `uv tool list` instead, which should list
`crewsaidarr 0.1.0`.)

Then check the binary runs:

```bash
cecli --version
```

Note: the `0.1.0` release was built from the pre-rename tree, so it provides
the `cecli` binary — the `cai` and `crewsaidarr` console scripts arrive with
the next release — and its self-reported version (`1.10.0.dev+...`) does not
match the distribution version. That mismatch is a known artifact of the
first release, not a wrong install: the distribution name and version from
`pip show` are the check that matters.

## Basic Configuration

We highly recommend using an `.crewsaidarr.conf.yml` file in your project directories. A good place to get started is:

```yaml
model: <model of your choice>
agent: true
auto-commits: true
auto-save: true
cache-prompts: true
check-update: true
enable-context-compaction: true
context-compaction-max-tokens: 0.8
show-model-warnings: true

agent-config:
  large_file_token_threshold: 8192
  skip_cli_confirmations: false

mcp-servers:
  mcpServers:
    context7:
      transport: http
      url: https://mcp.context7.com/mcp
```

### Run Program

If you are in the directory with your .crewsaidarr.conf.yml file, then simply running `crewsaidarr` will start the agent with your configuration. For best results, since terminal emulators can be finicky, we highly suggest running:

```bash
crewsaidarr --terminal-setup
```

On first run to configure keybindings for the program (notably `shift+enter`). Support for terminals is ongoing so feel free to make a github issue or chat in the discord for us to figure out what's needed to support automatically setting up a given terminal.

## Code signing policy

Windows installers and the bundled `ce-underscore.exe` are Authenticode-signed. **Code signing policy:** Free code signing provided by [SignPath.io](https://signpath.io/), certificate by [SignPath Foundation](https://signpath.org/). See the [code signing policy](https://github.com/CrewsAIdarr/CrewsAIdarr/blob/main/CODE_SIGNING_POLICY.md) for team roles, signing scope, and the privacy policy.

## Next steps...

See the [usage instructions](usage.html) to start coding with crewsaidarr.
