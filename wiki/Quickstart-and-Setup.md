# Quickstart and Setup

Everything in the course runs locally using the **Python 3.9+ standard library** and **Git**. No API keys, pip installs, Docker daemons, or external CDNs are required to run the baseline harness and verification suite.

---

## Prerequisites

* **Python 3.9 or newer** (`python3 --version`)
* **Git** (`git --version`) — required for Module 06 parallel worktree isolation labs
* **GNU Make** (`make --version`)
* *(Optional)* **Claude Code** or **VS Code** to attach an interactive agent client to the local MCP server

---

## 5-Minute Terminal Quickstart

Clone the repository and run the bootstrap + verification targets:

```bash
git clone https://github.com/JuniorAndChill/agentic-ai-engineering-course.git
cd agentic-ai-engineering-course

make bootstrap        # Verifies Python >= 3.9, Git, and creates .handoffs/ and logs/
make verify-harness   # Spawns reference_mcp_server.py over stdio and runs 14 gate probes
make test             # Runs all checks across Modules 01-06 (identical to GitHub Actions and GitLab CI)
```

---

## VS Code & Claude Code Setup

The reference MCP server ([`tool-registry/mcp-servers/reference_mcp_server.py`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/blob/main/tool-registry/mcp-servers/reference_mcp_server.py)) is pre-registered in the repository for both editors:

* **VS Code ([`.vscode/mcp.json`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/blob/main/.vscode/mcp.json) & [`.vscode/tasks.json`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/blob/main/.vscode/tasks.json)):**
  1. Open the repository root folder in VS Code.
  2. Press `Cmd/Ctrl + Shift + P` -> **`Tasks: Run Task`** -> choose **`Course: Verify Harness (Probes & Gates)`** or **`Course: Run All Checks`**.
  3. Start the `aci-reference` server from the VS Code MCP servers panel to call `repo_health` and `read_file` from Chat in Agent mode.
* **Claude Code ([`.mcp.json`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/blob/main/.mcp.json)):**
  1. Launch `claude` from the repository root.
  2. Approve the project-scoped `aci-reference` server when prompted and run `/mcp` to confirm connection.
  3. Test both sides of the boundary: ask it to read `README.md` via `aci-reference`, then ask it to read `/etc/hosts` and inspect the structured `ERR_BOUNDARY_VIOLATION` recovery payload.

> **Windows tip:** If your client cannot resolve `python3` on `PATH`, update `"command"` in `.mcp.json` or `.vscode/mcp.json` to your full Python interpreter path.

---

## Launching the Interactive HTML Consoles

Modules 02, 04, and 05 ship zero-dependency offline HTML consoles. Serve them locally with:

```bash
make serve
# Defaults to http://127.0.0.1:8080 (override port with `make serve PORT=9000`)
```

Available consoles once running:

| Module | Console URL | Purpose |
| :--- | :--- | :--- |
| **Module 02** | `http://127.0.0.1:8080/modules/02-prompt-engineering-8-part/prompt-compiler.html` | Toggle individual 8-part prompt contract gates and compare strict vs. vague specs |
| **Module 04** | `http://127.0.0.1:8080/modules/04-context-and-50pct-handoffs/context-meter.html` | Visualize mid-context dilution and the 50% circuit-breaker cutoff |
| **Module 05** | `http://127.0.0.1:8080/modules/05-harness-architecture-and-verification/telemetry-probe.html` | Inspect live probe results written to `logs/harness_telemetry.jsonl` |

---

## Complete `Makefile` Command Reference

| Command | Description |
| :--- | :--- |
| `make help` | List all available `Makefile` targets |
| `make bootstrap` | Check Python 3.9+, Git, repo status, and initialize `.handoffs/` + `logs/` |
| `make test` | Execute `mod1-demo`, `mod2-demo`, `mcp-smoke`, `mod4-demo`, `verify-harness`, and `mod6-demo` |
| `make mod1-demo` | Compare naive exception-throwing APIs against structured ACI error contracts |
| `make mod2-demo` | Run the 8-part prompt contract linter |
| `make mcp-smoke` | Run the in-process JSON-RPC self-test on `reference_mcp_server.py` |
| `make mod4-demo` | Verify the 50% context circuit breaker and validate `.handoffs/` files |
| `make verify-harness` | Spawn the MCP server subprocess over stdio, run 14 security/contract checks, and append JSONL telemetry |
| `make mod6-demo` | Build temporary `git worktree` checkouts and prove cross-worktree & credential isolation |
| `make new-handoff` | Stamp a fresh `.handoffs/handoff-YYYYMMDD-HHMMSS.md` checkpoint from `HANDOFF_TEMPLATE.md` |
| `make serve` | Start a local HTTP server bound to `127.0.0.1:8080` for HTML consoles |
| `make publish-wiki` | Sync the `wiki/` markdown pages to the GitHub or GitLab wiki (`.wiki.git`) of `origin`, or of `REMOTE=<name>` |
| `make clean` | Delete `logs/*.jsonl`, `__pycache__`, and OS metadata artifacts |

---

## Working With `[BREAKPOINT]` Exercises

Every module includes a passing baseline and a deliberate failure exercise marked in code with `[BREAKPOINT]`. Locate all breakpoints across the repo at any time with:

```bash
grep -rn "\[BREAKPOINT\]" modules/ tool-registry/
```

Follow the workflow in each module page:
1. Run the module's `make` target and confirm `[PASS]`.
2. Apply the `[BREAKPOINT]` edit to break a gate, schema, or cutoff policy.
3. Re-run the target and verify the probe exits non-zero naming the exact violated invariant.
4. Revert the break and confirm `make test` returns green.
