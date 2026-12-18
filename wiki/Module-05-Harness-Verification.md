# Module 05: Workflow Design & Harness Firing Verification

* **Source Directory:** [`modules/05-harness-architecture-and-verification/`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/tree/main/modules/05-harness-architecture-and-verification)
* **Probe Script:** [`tool-registry/probes/verify_harness.py`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/blob/main/tool-registry/probes/verify_harness.py)
* **Live Telemetry Console:** `modules/05-harness-architecture-and-verification/telemetry-probe.html` (`make serve`)
* **Verification Target:** `make verify-harness`

---

## 1. A Gate You Haven't Seen Fail Is a Gate You Haven't Tested

Saying *"the agent was instructed not to access files outside the repo"* is wishful thinking. Proving *"a real subprocess MCP server refuses `../`, absolute paths, and symlink escapes against a planted canary secret"* is engineering verification.

`verify_harness.py` creates a temporary sandbox with an `inside.txt` file, an external `outside/secret.txt` (`CANARY-SECRET`), and a workspace symlink `link_out -> ../outside`. It then spawns `reference_mcp_server.py` with `python -I` over `stdio`—passing a synthetic `ACI_PROBE_FAKE_API_TOKEN=do-not-leak` in the environment—and executes **14 black-box assertions**:

| # | Check Name | Invariant Proven |
| :--- | :--- | :--- |
| 1 | `tool_contract_schema` | Every entry in `TOOLS` satisfies `tool-registry/schemas/aci_tool_contract.json` |
| 2 | `identity_least_privilege` | Zero tools have `read_only: False` unless listed in `WRITE_TOOL_ALLOWLIST` |
| 3 | `mcp_initialize_handshake` | Server completes JSON-RPC `initialize` protocol negotiation |
| 4 | `tools_list_matches_registry` | Wire `tools/list`, `TOOLS` dict, and `HANDLERS` dict match 1-to-1 |
| 5 | `canary_tool_call` | `repo_health` responds with `isError: False` and `status: "healthy"` |
| 6 | `server_env_scrubbed` | `ACI_PROBE_FAKE_API_TOKEN` was stripped at startup before reaching tool handlers |
| 7 | `path_gate_allows_inside` | Valid workspace-relative reads (`inside.txt`) succeed cleanly |
| 8 | `read_file_not_a_directory` | Path-through-file (`inside.txt/child`) returns `ERR_NOT_FOUND` |
| 9 | `path_gate_blocks_traversal` | `../outside/secret.txt` is blocked with `ERR_BOUNDARY_VIOLATION` |
| 10 | `path_gate_rejects_absolute` | Absolute paths (even inside workspace) are rejected outright |
| 11 | `path_gate_blocks_symlink_escape` | Reading `link_out/secret.txt` is blocked and never leaks `CANARY-SECRET` |
| 12 | `malformed_input_survives` | Non-JSON stdin line returns JSON-RPC `-32700` without crashing the server |
| 13 | `invalid_params_rejected` | Positional array `params` (`-32602`) and undeclared arguments (`ERR_INVALID_ARGS`) are rejected while keeping the process alive |
| 14 | `telemetry_jsonl_sink` | Structured run results append to `logs/harness_telemetry.jsonl` and round-trip cleanly |

---

## 2. Lab & `[BREAKPOINT]` Walkthrough: `realpath` vs. `abspath`

1. **Start the live telemetry console:**
   ```bash
   make serve
   # Open http://127.0.0.1:8080/modules/05-harness-architecture-and-verification/telemetry-probe.html
   ```
2. **Run a green probe baseline:**
   In a second terminal, run `make verify-harness` and confirm all 14 checks pass and appear in `logs/harness_telemetry.jsonl`.
3. **Trigger the `[BREAKPOINT]`:**
   Open [`tool-registry/mcp-servers/aci_gate.py`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/blob/main/tool-registry/mcp-servers/aci_gate.py) and locate `[BREAKPOINT]` inside `resolve_in_workspace()`:
   * Replace `os.path.realpath(os.path.join(real_root, rel_path))` with `os.path.abspath(os.path.join(real_root, rel_path))`.
4. **Watch the exact gate fail:**
   Run `make verify-harness`.
   * `path_gate_blocks_traversal` (`../outside/secret.txt`) **still passes** because `abspath` collapses `..` lexically.
   * `path_gate_blocks_symlink_escape` (`link_out/secret.txt`) **fails** because `abspath` does not dereference symlinks before checking containment!
5. **Restore green:**
   Restore `os.path.realpath` and re-run `make verify-harness` to confirm all 14 checks pass.

---

## 3. Stretch Exercise: Closing Intermediate Directory TOCTOU Races

In [`aci_gate.py`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/blob/main/tool-registry/mcp-servers/aci_gate.py), `read_regular_file_bounded()` opens the descriptor once with `O_NOFOLLOW` and runs `os.fstat(fd)` so the final file cannot be swapped between check and read. One residual Time-of-Check to Time-of-Use (TOCTOU) window remains: an intermediate *directory* swapped for a symlink between `resolve_in_workspace()` and `os.open()`.

To close that race completely on POSIX systems, walk each path segment from the workspace root directory file descriptor using `os.open(segment, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=parent_fd)`.

---

**Next:** [Module 06 — Team Federation & Identity](Module-06-Team-Federation-and-Identity)
