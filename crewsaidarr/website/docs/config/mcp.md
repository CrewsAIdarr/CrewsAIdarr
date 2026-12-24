---
parent: Configuration
nav_order: 120
description: Configure Model Context Protocol (MCP) servers for enhanced AI capabilities.
---

# Model Context Protocol (MCP)

Model Context Protocol (MCP) servers extend crewsaidarr's capabilities by providing additional tools and functionality to the AI models. MCP servers can add features like git operations, context retrieval, and other specialized tools.

## Configuring MCP Servers

Crewsaidarr supports configuring MCP servers using the MCP Server Configuration schema. Please see the [Model Context Protocol documentation](https://modelcontextprotocol.io/introduction) for more information.

### Keepalive Mechanism

For HTTP-based servers, you can enable a keepalive mechanism to prevent connections from dropping during long idle periods. This is done by adding the `keepalive_interval` property to your server configuration.

- `keepalive_interval`: (Optional) An integer specifying the interval in seconds for sending a heartbeat (an `OPTIONS` request) to the server.
  - If not provided, it defaults to **300** seconds.
  - The value must be between **5** and **300** seconds.

Example with keepalive enabled:
```yaml
mcp-servers:
  mcpServers:
    context7:
      transport: http
      url: https://mcp.context7.com/mcp
      keepalive_interval: 60 # Send a heartbeat every 60 seconds
```

### Request Timeout

`timeout`: (Optional) The per-request timeout in **seconds** for a server's connection handshake and subsequent requests. This keeps a server that accepts a connection but never responds from blocking crewsaidarr indefinitely at startup.

- `timeout`: (Optional) A positive number of seconds.
  - If not provided, it defaults to **120** seconds (2 minutes) — generous enough for slow first-run bootstraps while still bounding a server that never responds.
  - It bounds the `initialize` handshake, the initial tool listing (`list_tools`), and later requests made on that server's session.

A server that stays silent past its timeout is marked as failed to connect (it is retried up to **3** times) instead of hanging crewsaidarr, so increase `timeout` for servers that legitimately take a while to start — for example a first-run `uvx`/`npx` download or a Docker image pull.

Example with a longer timeout:

```yaml
mcp-servers:
  mcpServers:
    serena:
      transport: stdio
      command: uvx
      args: [
        "--from",
        "git+https://github.com/oraios/serena",
        "serena",
        "start-mcp-server",
        "--context",
        "ide",
        "--project",
        "/path/to/project"
      ]
      timeout: 300 # Allow extra time for a first-run build
```

You have two ways of sharing your MCP server configuration with crewsaidarr.



> Today, CREWSAIDARR/Crewsaidarr supports connecting to MCP servers using stdio, http, and sse transports.

### Config Files

You can configure MCP servers in your `.crewsaidarr.conf.yml` file using either JSON or YAML format:

#### JSON Configuration

```yaml
mcp-servers: |
  {
    "mcpServers": {
      "git": {
        "transport": "http",
        "url": "http://localhost:8000"
      }
    }
  }
```

#### YAML Configuration

```yaml
mcp-servers:
  mcpServers:
    context7:
      transport: http
      url: https://mcp.context7.com/mcp
    deepwiki:
      transport: http
      url: https://mcp.deepwiki.com/mcp
```

Or specify a configuration file:

```yaml
mcp-servers-file: /path/to/mcp.json
```

These options are configurable in any of crewsaidarr's config file formats.

Also, you are able to say if you would like an mcp enabled/disabled in the config itself via `"enabled"` key. By default MCP servers are enabled, so you MUST explicitly disable them in the config if you don't wish for them to be included when crewsaidarr starts up.

### Flags

You can specify MCP servers directly on the command line using the `--mcp-servers` option with a JSON or YAML string:

#### Using a JSON String

```bash
crewsaidarr --mcp-servers '{"mcpServers":{"git":{"transport":"http","url":"http://localhost:8000"}}}'
```

#### Using a YAML String

```bash
crewsaidarr --mcp-servers 'mcpServers:
  context7:
    transport: http
    url: https://mcp.context7.com/mcp
  deepwiki:
    transport: http
    url: https://mcp.deepwiki.com/mcp'
```

#### Using a configuration file

Alternatively, you can store your MCP server configurations in a JSON or YAML file and reference it with the `--mcp-servers-file` option:

```bash
crewsaidarr --mcp-servers-file mcp.json
```

#### Specifying the transport

You can use the `--mcp-transport` flag to specify the transport for all configured MCP servers that do not have a transport specified.

```bash
crewsaidarr --mcp-transport http
```

### Environment Variables

You can also configure MCP servers using environment variables in your `.env` file using JSON or YAML format:

```
CREWSAIDARR_MCP_SERVERS={"mcpServers":{"git":{"transport": "stdio", "command":"uvx","args":["mcp-server-git"]}}}
```

Or specify a configuration file:

```
CREWSAIDARR_MCP_SERVERS_FILE=/path/to/mcp.json
```

## Troubleshooting

If you encounter issues with MCP servers:

1. Use the `--verbose` flag to see detailed information about MCP server loading
2. Check that the specified executables are installed and available in your PATH
3. Verify that your JSON or YAML configuration is valid

For more information about specific MCP servers and their capabilities, refer to their respective documentation.

## Common MCP Servers

Here are some commonly used MCP servers that can enhance crewsaidarr's capabilities:

### Chrome DevTools

Chrome DevTools MCP provides browser automation and debugging capabilities through Chrome's DevTools Protocol, enabling web page interaction, network monitoring, and performance analysis. It connects to a running Chrome instance and offers tools for web development testing and automation. Note: the configuration below requires you to start chrome with remote debugging enabled before starting the coding agent.

```yaml
mcp-servers:
  mcpServers:
    chrome-devtools:
      transport: stdio
      command: npx
      args: [
        "chrome-devtools-mcp@latest",
        "--browser-url",
        "http://127.0.0.1:9222"
      ]
```

### Context7

Context7 MCP provides up-to-date, version-specific documentation and code examples directly from the source into your LLM prompts, eliminating outdated information and hallucinations. It offers a streamlined integration experience with built-in caching mechanisms and is optimized for explorative agentic workflows.

```yaml
mcp-servers:
  mcpServers:
    context7:
      transport: http
      url: https://mcp.context7.com/mcp
```

### DeepWiki

DeepWiki MCP is an unofficial server that crawls Deepwiki URLs, converts pages to Markdown, and returns them as a single document or a list. It features domain safety, HTML sanitization, and link rewriting to provide clean, structured documentation from Deepwiki repositories.

```yaml
mcp-servers:
  mcpServers:
    deepwiki:
      transport: http
      url: https://mcp.deepwiki.com/mcp
```


### Eluvix

Eluvix MCP (`eluvix-mcp`) connects crewsaidarr to the Eluvix sovereign
routing gateway and memory fabric. Inside a `cai` run it provides three
tools (the server exposes 17 tools in total; these are the ones this
integration uses):

- `eluvix_route_chat` — route a chat/reasoning prompt through the Eluvix
  Switchyard balancer. Input: `prompt` (required), `system`, `model`
  (default `"auto"`), `temperature`, `max_tokens`.
- `eluvix_memory_query` — recall user-scoped memories from the Eluvix
  memory fabric. Input: `query` (required), `top_k` (default 5).
- `eluvix_memory_store` — store a durable user-scoped fact. Input:
  `content` (required), `level` (`L0`/`L1`/`L2`, default `L1`). Every
  write passes the forced-strength T5 response gate: injection is blocked
  fail-closed and PII is redacted before anything is stored.

Recall output from `eluvix_memory_query` arrives in the `cai` context
A-H6-marked as `mcp:eluvix-mcp` (untrusted external content), exactly like
any other external MCP server's results.

#### Transports

There are two transports, plus a stdio variant that bridges to a gateway:

**stdio (local).** Runs the server against your *local* Eluvix instance
and its *local* memory fabric — not the gateway's. One process per user
(`--user <id>`, or `ELUVIX_USER_ID`; default `default`). The binary ships
with the Eluvix repo (`@eluvix/router-core`, `eluvix-mcp` bin →
`dist/mcp-stdio.js`); there is no published npm package, so build it from
a checkout (`pnpm install && pnpm --filter @eluvix/router-core build`)
and point `command` at the built file, or at the `eluvix-mcp` bin if it is
on your PATH.

```yaml
mcp-servers:
  mcpServers:
    eluvix-mcp:
      transport: stdio
      command: node
      args: ["/path/to/eluvix/packages/router-core/dist/mcp-stdio.js", "--user", "josh"]
```

**stdio (remote bridge).** The same stdio process, but tool calls are
proxied to a gateway instead of the local instance — so the memory fabric
is the *gateway's*. Needs an `mcp`-scoped key:

```yaml
mcp-servers:
  mcpServers:
    eluvix-mcp:
      transport: stdio
      command: node
      args: [
        "/path/to/eluvix/packages/router-core/dist/mcp-stdio.js",
        "--user", "josh",
        "--remote", "http://127.0.0.1:3588/api/v1/mcp",
        "--api-key", "<elx_...>"
      ]
```

**Streamable HTTP.** Talks to a running gateway directly
(`POST /api/v1/mcp`). Needs an `mcp`-scoped key in the `Authorization`
header (or `x-api-key`):

```yaml
mcp-servers:
  mcpServers:
    eluvix-mcp:
      transport: http
      url: http://127.0.0.1:3588/api/v1/mcp
      headers:
        Authorization: "Bearer <elx_...>"
```

#### Keys and scoping

Create a key with the `mcp` scope (`POST /api/v1/keys`, body
`{"label": "cai-mcp", "scopes": ["mcp"], "userId": "<id>"}`); the default
scope is `chat`, which the MCP endpoint refuses with 403
`insufficient_scope`. Readonly keys are refused with 403
`forbidden_readonly_user` — use an `operator` (default) role, never a
readonly key. A key is bound to one user id; stdio's `--user` must match
the key's owner.

#### Where the config lives (user-owned only)

MCP server configs are trusted verbatim — including their `env`,
`command`, and `args` — so the eluvix-mcp entry belongs in user-owned
config only, never in a repo `.crewsaidarr` directory:

- your user config (`~/.crewsaidarr.conf.yml`,
  `~/.crewsaidarr/conf.yml`, or `~/.crewsaidarr/.crewsaidarr.conf.yml`)
  under the `mcp-servers:` key, or
- a file you own, e.g. `~/.crewsaidarr/mcp-servers.json`, passed as
  `cai --mcp-servers-files ~/.crewsaidarr/mcp-servers.json`, or
- inline: `cai --mcp-servers '{"mcpServers":{"eluvix-mcp":{...}}}'`.

Do not put it in a repo `.crewsaidarr.conf.yml`: anyone who can commit to
the repo could then make your `cai` spawn arbitrary commands. (The stdio
child also never inherits your whole environment: only allowlisted vars
plus the server config's own `env` mapping reach it.)

#### Loop budget

The gateway enforces a 2-hop loop budget (`x-eluvix-hops`): a request
that arrives with `x-eluvix-hops >= 2` is refused with 429
`MCP recursion loop blocked`. A mid-run `eluvix_route_chat` that would
route back into a harness returns 429 by design — that is the loop
prevention working, not an error to retry around.

#### Gotchas

- No published npm package: build `eluvix-mcp` from the Eluvix checkout.
- Local stdio talks to the *local* memory fabric; the gateway's memory
  needs `--remote` or HTTP.
- A malformed `--mcp-servers` JSON does not error: crewsaidarr logs a
  warning and falls back to a dummy server, so a typo silently yields no
  Eluvix tools. Validate the JSON (the parser accepts
  `{"mcpServers": {...}}` and nothing else at the top level) and check
  `--verbose` output for `Loading MCP server: eluvix-mcp`.
- `eluvix_multica_memory_store` (a fourth memory tool on the server) is
  Multica-only — it requires an `issue_key` and is not wired for `cai`.

Live verification steps (gateway round-trip, marking in a live transcript,
hop budget) are in `docs/eluvix-mcp-consumer-runbook.md`.

### GitHub

GitHub MCP provides access to GitHub repositories, issues, pull requests, and other GitHub resources. It enables AI models to interact with GitHub data, read repository contents, and perform various GitHub operations. The server runs in a Docker container and requires a GitHub Personal Access Token for authentication.

```yaml
mcp-servers:
  mcpServers:
    github:
      transport: stdio
      command: "docker"
      args: [
        "run",
        "-i",
        "--rm",
        "-e",
        "GITHUB_PERSONAL_ACCESS_TOKEN=<access_token>",
        "ghcr.io/github/github-mcp-server"
      ]
```

### Serena

Serena MCP provides LSP support for the current project, offering code analysis, symbol navigation, and project-specific tooling. It runs as a local stdio server and provides context-aware development assistance directly within the IDE environment.

```yaml
mcp-servers:
  mcpServers:
    serena:
      transport: stdio
      command: uvx
      args: [
        "--from",
        "git+https://github.com/oraios/serena",
        "serena",
        "start-mcp-server",
        "--context",
        "ide",
        "--project",
        "{project path}"
      ]
```

### You.com Search (Paid Service)

You.com MCP provides live web and news search with LLM-ready results, useful when the model needs current information — release notes, library docs, error messages — beyond its training cutoff, and as the search complement to `/web` (search first, then scrape the best result).

**Free tier — no account, no API key.** The `?profile=free` endpoint used in the configuration below is limited to 100 queries per day (rate limited per IP) and exposes the `you-search` tool only.

**Paid tier.** An [API key](https://you.com/platform?utm_source=crewsaidarr-crewsaidarr&utm_medium=oss_integration&utm_campaign=2026-07-oss-integrations&utm_content=docs) raises the rate limit and unlocks the remaining tools: `you-contents` (page content extraction), `you-research` (cited multi-source research), `you-finance`, `you-discover`, and `you-balance`. Usage beyond the free allowance is pay-as-you-go — see [pricing](https://you.com/pricing?utm_source=crewsaidarr-crewsaidarr&utm_medium=oss_integration&utm_campaign=2026-07-oss-integrations&utm_content=docs) and the [MCP server docs](https://you.com/docs/build-with-agents/mcp-server?utm_source=crewsaidarr-crewsaidarr&utm_medium=oss_integration&utm_campaign=2026-07-oss-integrations&utm_content=docs).

```yaml
mcp-servers:
  mcpServers:
    youcom:
      transport: http
      url: https://api.you.com/mcp?profile=free
      # With a You.com API key (unlocks you-contents and you-research):
      # url: https://api.you.com/mcp
      # headers:
      #   Authorization: "Bearer <your YDC_API_KEY>"
```
