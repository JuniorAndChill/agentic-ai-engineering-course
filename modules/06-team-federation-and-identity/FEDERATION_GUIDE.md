# Module 06: Federation Policy & Principal Boundary Reference

> See [`README.md`](./README.md) in this directory for the full walkthrough and `make mod6-demo` lab instructions.

## BYO Harness, Shared Contracts
Engineers may use their preferred harness (terminal CLI, VS Code tasks, or custom agent loops), provided all four repo contracts stay intact:
1. **Tool Registry (`tool-registry/schemas/`)** — Versioned ACI schemas & `read_only`/write flags.
2. **MCP Server Config (`.mcp.json`, `.vscode/mcp.json`)** — Pinned local stdio transport gated to each checkout's own root.
3. **Handoff Logs (`.handoffs/`)** — `<= 50%` context cutoff artifacts before session rotation.
4. **Telemetry & Gate Probes (`make test` / `make verify-harness`)** — Deterministic pass/fail in CI before PR merge.

## Identity Separation & Merge Rules
- **Human Principal:** Initiates intent, owns cloud/VCS admin tokens, and reviews high-risk diffs (`tool-registry/`, `WRITE_TOOL_ALLOWLIST`, `.github/workflows/`).
- **Workload / Agent Identity:** Ephemeral, least-privilege execution; `reference_mcp_server.py` scrubs inherited environment variables at startup so ambient shell secrets never reach tool handlers.
- **Worktree Isolation:** Run concurrent agents in separate `git worktree` checkouts (`one agent == one worktree == one branch`); block direct unreviewed pushes to `main`.
