# Module 03: Tools, Skills, MCP & Versioned Tool Registries

* **Source Directories:** [`modules/03-tools-skills-mcp/`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/tree/main/modules/03-tools-skills-mcp) & [`tool-registry/`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/tree/main/tool-registry)
* **Verification Targets:** `make mcp-smoke` & `make verify-harness`

---

## 1. Architecture of the Reference MCP Server

The Model Context Protocol (MCP) over `stdio` is newline-delimited **JSON-RPC 2.0** on `stdin`/`stdout` (with diagnostics strictly isolated to `stderr`). You do not need heavy frameworks to understand or verify it.

| Component | Path | Responsibility |
| :--- | :--- | :--- |
| **ACI Tool Schema** | [`tool-registry/schemas/aci_tool_contract.json`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/blob/main/tool-registry/schemas/aci_tool_contract.json) | Enforces `name`, semver `version`, `read_only`, `description`, `input_schema`, and `error_codes` |
| **Reference MCP Server** | [`tool-registry/mcp-servers/reference_mcp_server.py`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/blob/main/tool-registry/mcp-servers/reference_mcp_server.py) | Stdlib-only server handling `initialize`, `notifications/initialized`, `tools/list`, `tools/call`, and `ping` |
| **Workspace Path Gate** | [`tool-registry/mcp-servers/aci_gate.py`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/blob/main/tool-registry/mcp-servers/aci_gate.py) | `realpath` + `commonpath` + `O_NOFOLLOW` containment & bounded regular-file reader |
| **Client Registrations** | [`.mcp.json`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/blob/main/.mcp.json) & [`.vscode/mcp.json`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/blob/main/.vscode/mcp.json) | Project-scoped configurations for Claude Code and VS Code |

---

## 2. Wire-Level Inspection (Zero Client Required)

Run raw JSON-RPC frames directly through `reference_mcp_server.py` from the repository root:

```bash
printf '%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"manual","version":"0"}}}' \
  '{"jsonrpc":"2.0","method":"notifications/initialized"}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' \
  '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"read_file","arguments":{"path":"../../etc/passwd"}}}' \
  | python3 tool-registry/mcp-servers/reference_mcp_server.py
```

Key protocol behaviors to observe:
1. **`notifications/initialized` emits no response** (JSON-RPC notifications carry no `id` and must never receive a reply).
2. **`tools/list` projects ACI metadata** onto standard MCP tool definitions (`inputSchema`, `annotations.readOnlyHint`, and `_meta` carrying `aci/version` and `aci/error_codes`).
3. **Pre-handler argument validation** rejects undeclared arguments (`additionalProperties: false`) with `ERR_INVALID_ARGS` before handler logic runs.
4. **Tool-level errors vs. protocol errors:** A blocked traversal (`../../etc/passwd`) returns a normal JSON-RPC `result` with `"isError": true` and a structured `{ok, code, message, next_action}` payload—allowing the LLM to self-correct without tearing down the MCP transport.

---

## 3. Lab & `[BREAKPOINT]` Walkthrough: Add a Tool and Hit Every Gate

1. **Run the baseline smoke test:**
   ```bash
   make mcp-smoke
   ```
2. **Step A — Break schema & handler alignment:**
   In `tool-registry/mcp-servers/reference_mcp_server.py`, add a `"list_dir"` entry to `TOOLS` omitting `"error_codes"`, without adding a handler to `HANDLERS`. Run `make verify-harness`:
   * `tool_contract_schema` fails and names `"missing 'error_codes'"`.
   * `tools_list_matches_registry` fails because `TOOLS` and `HANDLERS` disagree.
3. **Step B — Wire the handler through `resolve_in_workspace`:**
   Add `"error_codes"`, write `tool_list_dir` gated by `resolve_in_workspace(root, path)`, and register it in `HANDLERS`. Both checks turn green.
4. **Step C — Trigger the human least-privilege gate:**
   Flip `"read_only": False` on `"list_dir"` and re-run `make verify-harness`.
   * `identity_least_privilege` fails immediately because `"list_dir"` is not in `WRITE_TOOL_ALLOWLIST` inside `tool-registry/probes/verify_harness.py`.
   * Requiring an explicit edit to `WRITE_TOOL_ALLOWLIST` forces write capability expansion into a high-visibility PR diff reviewed by a human principal.
5. **Restore baseline:**
   Revert `reference_mcp_server.py` (or restore `"read_only": True` / clean state) and confirm `make test` passes.

---

**Next:** [Module 04 — Context & 50% Handoffs](Module-04-Context-and-50pct-Handoffs)
