# Tool Registry and MCP Reference

This page specifies the wire protocol, JSON Schema contracts, built-in tools, error codes, and environment allowlists enforced by [`tool-registry/`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/tree/main/tool-registry).

---

## 1. Server Transport & Capabilities

* **Implementation:** [`tool-registry/mcp-servers/reference_mcp_server.py`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/blob/main/tool-registry/mcp-servers/reference_mcp_server.py)
* **Server Identity:** `aci-reference-server` (`v1.1.0`)
* **Transport:** Newline-delimited JSON-RPC 2.0 over `stdin` / `stdout` (diagnostics on `stderr`)
* **Supported MCP Protocol Versions:** `2025-11-25` (default/latest), `2025-06-18`, `2025-03-26`, `2024-11-05`
* **Supported JSON-RPC Methods:**
  * `initialize` — negotiates `protocolVersion` and returns `capabilities.tools` (`listChanged: false`)
  * `notifications/initialized` — client readiness notification (no reply)
  * `ping` — keepalive health check (`{}`)
  * `tools/list` — returns registered tools projected into MCP format
  * `tools/call` — validates arguments against `input_schema` and invokes handler

### CLI Invocation Modes

```bash
# Default mode launched by .mcp.json and .vscode/mcp.json (rooted to active checkout)
python3 tool-registry/mcp-servers/reference_mcp_server.py

# Explicit root override (used by isolated test fixtures)
python3 tool-registry/mcp-servers/reference_mcp_server.py --root /path/to/workspace

# Fast in-process smoke test (no client needed)
python3 tool-registry/mcp-servers/reference_mcp_server.py --smoke
```

---

## 2. Environment Scrubbing Policy (`ENV_ALLOWLIST`)

On `serve()` startup, `scrub_environment()` deletes every inherited environment variable not in `ENV_ALLOWLIST`:

```python
ENV_ALLOWLIST = {
    "PATH", "HOME", "LANG", "LC_ALL", "LC_CTYPE",
    "TMPDIR", "TEMP", "TMP", "SYSTEMROOT", "PYTHONIOENCODING",
}
```

Any ambient developer secret (`GITHUB_TOKEN`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `AWS_SECRET_ACCESS_KEY`) is purged before the first JSON-RPC line is read.

---

## 3. ACI Tool Registry Schema (`aci_tool_contract.json`)

Every entry in `TOOLS` is validated against [`tool-registry/schemas/aci_tool_contract.json`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/blob/main/tool-registry/schemas/aci_tool_contract.json):

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "ACI Tool Contract",
  "type": "object",
  "required": [
    "name",
    "version",
    "read_only",
    "description",
    "input_schema",
    "error_codes"
  ]
}
```

* **`version`** must match strict semver (`^\d+\.\d+\.\d+$`).
* **`read_only: false`** fails CI (`identity_least_privilege`) unless the tool name is explicitly added to `WRITE_TOOL_ALLOWLIST` in [`tool-registry/probes/verify_harness.py`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/blob/main/tool-registry/probes/verify_harness.py).

---

## 4. Built-in Tools & Error Catalog

### `repo_health` (`v1.0.0`, `read_only: true`)
Returns deterministic workspace health metadata and surviving environment variable *names* (never values) so probes can verify `scrub_environment()`.

* **Arguments:** `{}` (`additionalProperties: false`)
* **Success Payload (`isError: false`):**
  ```json
  {
    "ok": true,
    "status": "healthy",
    "path_gate": "realpath",
    "tools": ["read_file", "repo_health"],
    "env_keys": ["HOME", "LANG", "PATH", "PYTHONIOENCODING", "TMPDIR"]
  }
  ```

### `read_file` (`v1.0.0`, `read_only: true`)
Reads a UTF-8 regular text file inside the workspace root, capped at **`MAX_READ_BYTES` (65,536 bytes / 64 KiB)**.

* **Arguments:** `{"path": "<workspace-relative-path>"}` (`required: ["path"]`, `additionalProperties: false`)
* **Filesystem Gate (`aci_gate.py`):**
  1. Rejects empty strings, NUL bytes, drive letters, and absolute paths (`os.path.isabs`).
  2. Resolves symlinks and `..` via `os.path.realpath` and checks `os.path.commonpath([real_root, real_target]) == real_root`.
  3. Opens once with `O_RDONLY | O_NOFOLLOW | O_NONBLOCK`, verifies `stat.S_ISREG(os.fstat(fd).st_mode)`, and reads at most `MAX_READ_BYTES + 1` bytes.

### Structured ACI Error Codes (`read_file`)

All tool-level failures return JSON-RPC `result` with `"isError": true` and JSON text `{ok: false, code, message, next_action}`:

| Error Code | Trigger Condition | Recovery `next_action` |
| :--- | :--- | :--- |
| `ERR_INVALID_ARGS` | Missing `path`, wrong type, or undeclared extra arguments | Call tool with arguments matching its `inputSchema` from `tools/list` |
| `ERR_BOUNDARY_VIOLATION` | Absolute path, `../` escape, symlink escape, or post-check symlink (`O_NOFOLLOW`) | Pass a path relative to the workspace root, with no `..` or links that leave it |
| `ERR_NOT_FOUND` | Missing file, directory/device target, or path through a regular file (`file.txt/child`) | Check the path; pass a regular file path relative to the workspace root |
| `ERR_PERMISSION_DENIED` | OS permission check blocks reading the file | Do not retry blindly; ask the human principal if access is required |
| `ERR_TOO_LARGE` | File exceeds `65536` bytes (`MAX_READ_BYTES`) | Read a smaller file or ask the human principal for a ranged-read tool |
| `ERR_NOT_TEXT` | File bytes are not valid UTF-8 | Only UTF-8 text files can be read with this tool |
| `ERR_IO` | Unexpected OS-level read error | Check that the path names a valid readable file inside the workspace |

### JSON-RPC Protocol Error Codes

| Code | Meaning | When Returned |
| :--- | :--- | :--- |
| `-32700` | Parse error | Malformed JSON line on `stdin` (server stays alive) |
| `-32600` | Invalid Request | Missing `"jsonrpc": "2.0"` or non-string `"method"` |
| `-32601` | Method not found | Unrecognized JSON-RPC method |
| `-32602` | Invalid params | Non-object `params` (e.g., positional array), unknown tool name, or non-object `arguments` |
| `-32603` | Internal error | Uncaught exception inside a handler (preserves request `id` and logs traceback to `stderr`) |

---

## 5. Checklist for Registering a New Tool

1. Define the contract entry in `TOOLS` inside `reference_mcp_server.py` with semver `version`, `read_only`, `input_schema` (`additionalProperties: false`), and `error_codes`.
2. Route any filesystem access through `resolve_in_workspace()` (and bounded descriptor reads) in `aci_gate.py`.
3. Return `_aci_ok(...)` on success and `_aci_error(code, message, next_action)` on recoverable tool failures.
4. Register the function in `HANDLERS`.
5. If `read_only` is `False`, obtain human review and add the tool name to `WRITE_TOOL_ALLOWLIST` in `tool-registry/probes/verify_harness.py`.
6. Add adversarial test cases to `smoke_test()` and `verify_harness.py`, then run `make test`.
