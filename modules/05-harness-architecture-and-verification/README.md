# Module 05: Workflow Design & Harness Firing Verification

**Lab deliverable:** `make verify-harness`, plus the live console at `telemetry-probe.html`.

## What the probe actually proves
`tool-registry/probes/verify_harness.py` spawns the reference MCP server as a subprocess and talks to it over stdio, the same way Claude Code or VS Code would. It then checks:

| Check | What fails it |
| :--- | :--- |
| `tool_contract_schema` | A tool in the registry drifts from `tool-registry/schemas/aci_tool_contract.json` |
| `identity_least_privilege` | A write-capable tool is registered without being added to `WRITE_TOOL_ALLOWLIST` |
| `mcp_initialize_handshake` | The server can't complete the MCP `initialize` handshake |
| `tools_list_matches_registry` | What the client sees, `TOOLS`, and `HANDLERS` don't all agree |
| `canary_tool_call` | `repo_health` doesn't answer over the wire |
| `server_env_scrubbed` | A fake API token the probe passes in is still visible to tool code |
| `path_gate_allows_inside` | The gate is so strict it blocks legitimate reads |
| `read_file_not_a_directory` | `inside.txt/child` (a path through a file) returns anything but `ERR_NOT_FOUND` |
| `path_gate_blocks_traversal` | `../outside/secret.txt` is readable |
| `path_gate_rejects_absolute` | An absolute path is accepted, even one inside the workspace |
| `path_gate_blocks_symlink_escape` | A symlink inside the workspace can read a file outside it |
| `malformed_input_survives` | One line of invalid JSON crashes the server |
| `invalid_params_rejected` | Array `params` or an argument not in `inputSchema` gets through, or crashes the server |
| `telemetry_jsonl_sink` | The run can't be logged and read back |

The probe runs against a throwaway fixture workspace with a planted canary secret outside it, so a failing gate shows up as a leak, not a guess.

## [BREAKPOINT] exercise
1. Run `make serve` and open http://127.0.0.1:8080/modules/05-harness-architecture-and-verification/telemetry-probe.html
2. In `tool-registry/mcp-servers/aci_gate.py`, follow the `[BREAKPOINT]` comment: swap `os.path.realpath` for `os.path.abspath`.
3. Run `make verify-harness`. Exactly one check fails: `path_gate_blocks_symlink_escape`. The console turns red.
4. Explain to a partner why `../` is still blocked but the symlink is not. Restore `realpath` and re-run.

## Stretch exercise: the race that's left
`read_file` opens the file once and checks the descriptor (`fstat`), so the file can't be swapped between "is it regular?" and "read it", and `O_NOFOLLOW` refuses a symlink planted at the last path component. One race remains: a *directory* in the path swapped for a symlink between the gate and `open()`. Read `read_regular_file_bounded` in `aci_gate.py`, then sketch how walking the path with `os.open(..., dir_fd=...)` one component at a time closes it.

**Takeaway:** "the agent was told not to read outside the repo" is prompt prose. "The tool can't" is a gate, and a gate you haven't seen fail is a gate you haven't tested.
