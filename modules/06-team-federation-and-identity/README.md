# Module 06: Identity, Zero-Trust Gates & Team Federation

**Lab deliverables:** `make mod6-demo` (`lab/worktree_isolation_lab.py`) + `FEDERATION_GUIDE.md` + shared `.mcp.json` / `.vscode/mcp.json`.

## 1. BYO Harness, Shared Contracts

On a real engineering team, you will not force every developer onto the same client UI: one uses Claude Code in a terminal, another uses VS Code agent mode, and CI runs headless scripts. You don't standardize the chat client—you standardize **four repository contracts** checked into Git:

| Contract | Repo Artifact | What It Guarantees |
| :--- | :--- | :--- |
| **1. Tool Registry** | `tool-registry/schemas/aci_tool_contract.json` | Every tool declares semver, `read_only`, `input_schema`, and `error_codes` |
| **2. Pinned MCP Transport** | `.mcp.json` & `.vscode/mcp.json` | Every client attaches to the same local stdio server gated to its own checkout |
| **3. Context Handoffs** | `.handoffs/HANDOFF_TEMPLATE.md` | Sessions rotate at `<= 50%` context with verified-only state |
| **4. Merge Gate Probes** | `make test` & `.github/workflows/ci.yml` | PRs fail deterministically if a gate, contract, or `WRITE_TOOL_ALLOWLIST` drifts |

## 2. Identity Separation & Parallel Worktree Isolation

Running two agents simultaneously in the same working directory guarantees race conditions: dirty edits collide, `git checkout` underfoot corrupts file reads, and one agent's scratch file pollutes the other's context.

- **Human Principal vs. Agent Workload:** The human initiates intent, owns production/admin credentials, and reviews diffs to `WRITE_TOOL_ALLOWLIST` and `main`. The agent process scrubs inherited environment variables (`scrub_environment()`) and runs with least privilege.
- **One Agent = One Git Worktree:** `git worktree add` gives each concurrent agent its own filesystem root and branch while sharing the underlying `.git` object store—zero re-cloning, zero cross-agent file collisions. Because `reference_mcp_server.py` derives `DEFAULT_ROOT` from `__file__` inside that checkout (and ignores environment overrides), each worktree's MCP server cannot read its sibling worktree.

### Running Real Worktrees on This Repo
Once your folder is a Git repo (`git init && git add -A && git commit -m "Course baseline"` if you unzipped an archive):

```bash
# Create two isolated sibling checkouts from the repo root
git worktree add ../course-agent-a -b agent/a-list-dir
git worktree add ../course-agent-b -b agent/b-audit

# Launch an agent client inside ../course-agent-a (its .mcp.json gates reads to ../course-agent-a)
# When finished and `make test` is green, review the diff from main and clean up:
git worktree remove ../course-agent-a
git worktree remove ../course-agent-b
```

## 3. Automated Worktree Lab & `[BREAKPOINT]`

`lab/worktree_isolation_lab.py` builds a real temporary Git repository, checks out two sibling `git worktree` branches (`worktree-agent-a` and `worktree-agent-b`), spawns two live MCP servers over `stdio`, and verifies branch isolation, cross-worktree boundary blocking, and credential/env immunity. For the merge gate, it adds an unapproved write tool on Agent A's branch and runs that worktree's own `verify_harness.py`, the same command CI runs. The branch fails `identity_least_privilege`, Agent B's branch stays green, and Agent A passes only after a human adds the tool to `WRITE_TOOL_ALLOWLIST`.

1. Run the passing baseline:
   ```bash
   make mod6-demo
   ```
2. Open `modules/06-team-federation-and-identity/lab/worktree_isolation_lab.py` and locate `[BREAKPOINT]`:
   - Uncomment `agent_a_extra_args = ["--root", base]` so Agent A's MCP server is rooted at the shared parent directory instead of its own worktree checkout.
3. Re-run `make mod6-demo`. Two checks turn `FAIL`. `cross_worktree_read_blocked` fails because Agent A can now read `worktree-agent-b/agent_b_canary.txt` (`CANARY-PRIVATE-TO-AGENT-B`). `principal_env_and_root_override_ignored` fails too: with the root moved up a level, `agent_a_wip.txt` is no longer at the path Agent A expects. A wrong root breaks isolation *and* the agent's own work, which is why each checkout pins its own.
4. Comment that line back out and confirm `make mod6-demo` (and `make test`) is green.
