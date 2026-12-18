# Module 06: Identity, Zero-Trust Gates & Team Federation

* **Source Directory:** [`modules/06-team-federation-and-identity/`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/tree/main/modules/06-team-federation-and-identity)
* **Policy Reference:** [`FEDERATION_GUIDE.md`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/blob/main/modules/06-team-federation-and-identity/FEDERATION_GUIDE.md)
* **Verification Target:** `make mod6-demo`

---

## 1. Principal Identity vs. Agent Workload Identity

A secure engineering team separates **who authorizes intent** from **what executes tool calls**:

* **Human Principal:** Owns production cloud credentials and VCS admin tokens, initiates branches/worktrees, and explicitly approves high-risk PR diffs (`tool-registry/`, `WRITE_TOOL_ALLOWLIST`, `.github/workflows/`).
* **Agent Workload:** Runs as an ephemeral, least-privilege local process. `reference_mcp_server.py` calls `scrub_environment()` before serving any request, dropping ambient shell tokens (`GITHUB_TOKEN`, `AWS_SECRET_ACCESS_KEY`, `GITHUB_ADMIN_TOKEN`) so tool handlers cannot exfiltrate them.

---

## 2. Parallel Multi-Agent Execution With `git worktree`

Running two concurrent agents in the same checkout guarantees race conditions: uncommitted edits collide, `git checkout` mutates files mid-read, and scratch artifacts pollute sibling contexts.

The deterministic pattern is **One Agent = One Git Worktree = One Branch**:

```mermaid
flowchart TD
    GitStore[".git Shared Object Store (main)"] --> WTA["../course-agent-a (branch: agent/a-list-dir)"]
    GitStore --> WTB["../course-agent-b (branch: agent/b-audit)"]
    WTA --> MCPA["MCP Server A (root pinned to ../course-agent-a)"]
    WTB --> MCPB["MCP Server B (root pinned to ../course-agent-b)"]
    MCPA -.->|"Blocked by realpath gate"| WTB
```

### Practical Worktree Workflow

```bash
# Spawn two isolated checkouts sharing the local .git object store (zero re-cloning)
git worktree add ../course-agent-a -b agent/a-list-dir
git worktree add ../course-agent-b -b agent/b-audit

# Launch an agent client inside ../course-agent-a
# Its .mcp.json spawns reference_mcp_server.py rooted strictly to ../course-agent-a

# Verify on the branch, merge via PR review, then clean up:
git worktree remove ../course-agent-a
git worktree remove ../course-agent-b
```

Because `reference_mcp_server.py` derives `DEFAULT_ROOT` from `__file__` inside each worktree—and refuses environment variable overrides like `ACI_WORKSPACE_ROOT`—Agent A cannot read or clobber Agent B's sibling directory.

---

## 3. Lab & `[BREAKPOINT]` Walkthrough

[`lab/worktree_isolation_lab.py`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/blob/main/modules/06-team-federation-and-identity/lab/worktree_isolation_lab.py) builds a real temporary Git repository, creates `worktree-agent-a` (`agent/a-feature`) and `worktree-agent-b` (`agent/b-audit`), launches live MCP stdio servers in each, and verifies five federation invariants:

1. `worktrees_on_isolated_branches` — `main` stays clean while worktrees sit on dedicated branches.
2. `uncommitted_state_isolated` — Agent B reads its own canary file and cannot see Agent A's uncommitted WIP.
3. `cross_worktree_read_blocked` — Agent A cannot traverse `../worktree-agent-b/` to read `CANARY-PRIVATE-TO-AGENT-B`.
4. `principal_env_and_root_override_ignored` — Injected `GITHUB_ADMIN_TOKEN` is scrubbed and `ACI_WORKSPACE_ROOT` fails to redirect Agent A's root.
5. `merge_gate_blocks_unapproved_write_tool` — Registering `"shell_exec"` with `read_only: False` on Agent A's branch fails `verify_harness.py` (`identity_least_privilege`) while Agent B stays green, passing only after human approval in `WRITE_TOOL_ALLOWLIST`.

### Triggering the `[BREAKPOINT]`

1. Run `make mod6-demo` and confirm all 5 checks pass.
2. Open `modules/06-team-federation-and-identity/lab/worktree_isolation_lab.py` and uncomment:
   ```python
   agent_a_extra_args = ["--root", base]
   ```
   This roots Agent A's MCP server at the shared parent folder instead of its own worktree checkout.
3. Re-run `make mod6-demo`. Two checks fail immediately:
   * `cross_worktree_read_blocked` fails because Agent A leaks `worktree-agent-b/agent_b_canary.txt`.
   * `principal_env_and_root_override_ignored` fails because Agent A's own relative workspace paths break when the root shifts upward.
4. Re-comment the line and run `make test` to verify the entire repository is green.

---

**Next:** [Tool Registry & MCP Reference](Tool-Registry-and-MCP-Reference)
