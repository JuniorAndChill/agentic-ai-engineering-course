# Module 03: Tools, Skills, MCP & Versioned Tool Registries

**Lab deliverable:** the reference MCP server attached to your own client, plus one new tool that passes the contract gate.

## The pieces
| File | Role |
| :--- | :--- |
| `tool-registry/schemas/aci_tool_contract.json` | The contract every tool must satisfy: `name`, semver `version`, `read_only`, `description`, `input_schema`, `error_codes` |
| `tool-registry/mcp-servers/reference_mcp_server.py` | A stdlib-only MCP server: `initialize`, `tools/list`, `tools/call`, `ping` over stdio |
| `tool-registry/mcp-servers/aci_gate.py` | The `realpath` workspace gate every filesystem tool goes through |
| `.mcp.json` | Project-scoped server config for Claude Code |
| `.vscode/mcp.json` | The same server for VS Code's MCP support |

## 1. Talk to the server by hand (no client needed)
MCP over stdio is just newline-delimited JSON-RPC. Run this from the repo root:

```bash
printf '%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"me","version":"0"}}}' \
  '{"jsonrpc":"2.0","method":"notifications/initialized"}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' \
  '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"read_file","arguments":{"path":"../../etc/passwd"}}}' \
  | python3 tool-registry/mcp-servers/reference_mcp_server.py
```

Notice three things: the notification gets no reply, `tools/list` returns JSON Schemas the model will read, and the blocked read comes back as a normal result with `isError: true` and a `next_action`, not as a protocol error. That's the difference between "the call failed" and "the tool told the agent how to recover".

## 2. Attach it to your client
The server enforces each tool's `input_schema` before the handler runs, so an argument the schema doesn't declare comes back as `ERR_INVALID_ARGS`. It also drops every inherited environment variable outside a short allowlist at startup, so tokens in your shell never reach tool code.

- **Claude Code:** open the repo root. `.mcp.json` is picked up automatically; approve the `aci-reference` server when prompted, then run `/mcp` to confirm it's connected. Ask it to "read README.md with the aci-reference server", then ask it to read `/etc/hosts` and watch the gate answer.
- **VS Code:** open the folder. `.vscode/mcp.json` registers the server; start it from the MCP servers list and use it from Chat in agent mode.

If your client can't find `python3` (common on Windows), change `command` to the full path of your interpreter.

## 3. [BREAKPOINT] Add a tool, break the gate, fix it
1. In `reference_mcp_server.py`, add a `list_dir` entry to `TOOLS` but leave out `error_codes`, and don't write a handler yet. Run `make verify-harness` (not `make test`, which stops early at `mcp-smoke` for the same reason). Two checks fail: `tool_contract_schema` names the missing field, and `tools_list_matches_registry` shows the tool has no handler and that `tools/list` broke for every client.
2. Add the field back, implement `tool_list_dir` using `resolve_in_workspace`, and register it in `HANDLERS`. `tools_list_matches_registry` goes green only when the wire, `TOOLS` and `HANDLERS` all agree.
3. Now set `"read_only": False` on it. `identity_least_privilege` fails until a human adds the tool to `WRITE_TOOL_ALLOWLIST` in `tool-registry/probes/verify_harness.py`. That allowlist edit is the review gate: it shows up in the diff, with a name on it.
4. Set it back to `True` and make sure `make test` is green before you move on.
