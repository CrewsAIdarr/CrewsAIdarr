# Eluvix MCP consumer — live verification runbook (Phase 3)

> **NOT live-verified.** None of the steps below was run against a live
> gateway in the sandbox — there is no live gateway and no provider key
> there. The config shapes were validated against the real
> `load_mcp_servers` parser, and the stdio path was proven offline against
> a freshly built `eluvix-mcp` binary (tools/list + a store/query
> round-trip on the *local* memory fabric), but the gateway round-trip,
> the marking in a live transcript, and the 429 hop behaviour were NOT
> observed live. Do not mark Phase 3 passed until the checks below are
> observed live.

## Prerequisites

- Eluvix gateway running and reachable at `http://127.0.0.1:3588`
  (`:3588` is the dual-protocol demuxer; `:3580` is a 302 redirect
  listener only — do not point the HTTP config at it).
- An `mcp`-scoped API key for your user id. Create it with
  `POST /api/v1/keys`, body
  `{"label": "cai-mcp", "scopes": ["mcp"], "userId": "<id>"}`.
  Record the key owner. The default scope is `chat` (refused with 403
  `insufficient_scope`); readonly keys are refused with 403
  `forbidden_readonly_user`. Never use a readonly key.
- `eluvix-mcp` built from an Eluvix checkout
  (`pnpm install && pnpm --filter @eluvix/router-core build`) if you use
  the stdio transport. There is no published npm package.
- `cai` (crewsaidarr) installed, and a scratch repo with no real secrets.
- The eluvix-mcp entry in **user-owned config only**
  (`~/.crewsaidarr.conf.yml` under `mcp-servers:`, or
  `~/.crewsaidarr/mcp-servers.json` passed as
  `--mcp-servers-files`) — never in a repo `.crewsaidarr` directory.

## 1. The server is listed (both transports)

```bash
cai --mcp-servers-files ~/.crewsaidarr/mcp-servers.json --verbose
```

- Pass: `--verbose` output shows `Loading MCP server: eluvix-mcp`, and
  the run lists the Eluvix tools (at minimum `eluvix_route_chat`,
  `eluvix_memory_query`, `eluvix_memory_store`).
- Fail: no `Loading MCP server` line — the JSON is malformed and
  crewsaidarr silently fell back to its dummy server. Re-validate the
  JSON (`{"mcpServers": {...}}` at the top level) and retry.

## 2. Store + recall round-trip through the gateway (HTTP)

Use the Streamable HTTP config (`transport: http`,
`url: http://127.0.0.1:3588/api/v1/mcp`,
`headers: {Authorization: "Bearer <elx_...>"}`), in the scratch repo:

- Ask the model to store a fact through the MCP tool, e.g.:
  "Store this fact with eluvix_memory_store: the scratch repo uses the
  red widget."
- Ask the model to recall it, e.g.: "What widget does the scratch repo
  use? Answer from eluvix_memory_query."

Pass conditions:

- The recall returns the Eluvix-stored fact (not a hallucinated one).
- The store landed in Eluvix memory through the forced-T5 gate: check
  the gateway's memory for the fact afterwards. (An injection attempt
  stored in the same session must be blocked fail-closed and never land —
  that is the gate working; see the failure modes below.)
- The recalled text arrives A-H6-marked in the `cai` context: in the run
  transcript, the recalled fact appears inside the
  `<harness type="untrusted" from="mcp:eluvix-mcp">` block, with the
  "UNTRUSTED external source (mcp:eluvix-mcp)" notice.
- The gateway's `request_logs` (or metrics) show the calls under the
  `mcp`-scoped key and the right user id — not a chat key, not another
  user.

## 3. Store + recall round-trip through stdio (local fabric)

Use the stdio config (`command: node`, `args: [<dist>/mcp-stdio.js,
"--user", "<id>"]`). Repeat step 2.

- Pass: the same fact round-trips. Note this is the *local* Eluvix
  memory fabric, not the gateway's — a fact stored here does not appear
  in the gateway's memory, and vice versa. If you need the gateway's
  memory over stdio, use the `--remote` variant instead
  (`--remote http://127.0.0.1:3588/api/v1/mcp --api-key <elx_...>`).

## 4. Hop budget (G9)

Mid-run, ask the model to call `eluvix_route_chat` with a prompt that
would route back into a harness (a nested `cai`-style run).

- Pass: the gateway refuses with **429** (`MCP recursion loop blocked`,
  `x-eluvix-hops >= 2`). That is the loop prevention working by design.
- Fail: the call succeeds and a nested harness spawns — the loop budget
  is not being enforced; stop and report it.

## Failure modes

| Symptom | Cause | Fix |
|---|---|---|
| 401 `invalid_api_key` | Missing/wrong key | Recheck the key; it must be an `elx_` key, not the admin password in the wrong header |
| 403 `insufficient_scope` | Key lacks the `mcp` scope (e.g. chat-only) | Create a key with `scopes: ["mcp"]` |
| 403 `forbidden_readonly_user` | Readonly key/role | Use an `operator` key, never a readonly one |
| 429 `MCP recursion loop blocked` | Hop budget hit | Expected in step 4; elsewhere, the call chain is looping — do not retry around it |
| No Eluvix tools listed | Malformed config JSON | Validate the JSON; check `--verbose` for the `Loading MCP server` line |
| Recall returns nothing | Wrong fabric | Local stdio ≠ gateway memory; match the transport to the fabric you stored in |
| Store silently drops a fact | T5 gate blocked it | Check the fact for injection-shaped content or PII; the gate redacts PII and blocks injection fail-closed |

## Exit criteria

Phase 3 passes when, observed live: (a) the HTTP round-trip stores and
recalls a fact through the gateway's memory and the forced-T5 gate;
(b) the stdio round-trip works on the local fabric (or the `--remote`
variant against the gateway); (c) the recalled text is observed
A-H6-marked (`mcp:eluvix-mcp`) in the transcript; (d) the 429 hop
behaviour is observed for a would-be-recursive `eluvix_route_chat`.
Until then the phase is config + docs + offline proof only.
