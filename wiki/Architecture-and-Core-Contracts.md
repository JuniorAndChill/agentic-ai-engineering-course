# Architecture and Core Contracts

Production agent engineering fails when teams treat system prompts as security boundaries or standardize on a single developer's chat UI while leaving tool execution unconstrained.

This architecture separates **non-deterministic model reasoning** from **deterministic harness enforcement** across four layered defenses and four Git-tracked repository contracts.

---

## The Four Deterministic Layers

```mermaid
flowchart TB
    subgraph L1["Layer 1: Typed Prompt Contract (Module 02)"]
        P["8-Part Prompt Spec + Fail-Closed Inputs + CI Linter"]
    end
    subgraph L2["Layer 2: Context Lifecycle & Circuit Breaker (Module 04)"]
        C["<= 50% Context Cutoff + Verified .handoffs/ Snapshots"]
    end
    subgraph L3["Layer 3: Agent-Computer Interface / ACI (Modules 01 & 03)"]
        A["Strict input_schema + Bounded Reads (64 KiB) + {code, message, next_action}"]
    end
    subgraph L4["Layer 4: Zero-Trust Gates & Principal Identity (Modules 05 & 06)"]
        G["realpath + O_NOFOLLOW + Env Allowlist Scrub + Git Worktree Isolation + WRITE_TOOL_ALLOWLIST"]
    end
    L1 --> L2 --> L3 --> L4
```

| Layer | Responsibility | Where It Lives | Enforced By |
| :--- | :--- | :--- | :--- |
| **Layer 4: Gate & Identity** | Make unauthorized reads, symlink escapes, secret inheritance, and unreviewed write tools impossible | [`aci_gate.py`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/blob/main/tool-registry/mcp-servers/aci_gate.py), [`reference_mcp_server.py`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/blob/main/tool-registry/mcp-servers/reference_mcp_server.py) | `make verify-harness` & `make mod6-demo` |
| **Layer 3: ACI & Tool Contract** | Validate tool arguments pre-handler, cap output bytes, and return machine-actionable recovery instructions (`next_action`) | [`aci_tool_contract.json`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/blob/main/tool-registry/schemas/aci_tool_contract.json) | `make mod1-demo` & `make mcp-smoke` |
| **Layer 2: Context Lifecycle** | Rotate sessions before mid-context dilution degrades constraint adherence; carry forward only verified facts | [`.handoffs/HANDOFF_TEMPLATE.md`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/blob/main/.handoffs/HANDOFF_TEMPLATE.md) | `make mod4-demo` |
| **Layer 1: Prompt Contract** | Bound output format, scope limits, and missing-input behavior on Turn 1 | [`verify_prompt_contract.py`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/blob/main/modules/02-prompt-engineering-8-part/lab/verify_prompt_contract.py) | `make mod2-demo` |

> **Design rule:** If deterministic code can make a bad state unrepresentable, enforce it in **Layer 4** or **Layer 3**—never in **Layer 1** prompt prose.

---

## BYO Harness, Four Shared Repository Contracts

Engineers on the same team can run Claude Code, VS Code Agent Mode, or custom CLI scripts against the same repository safely because all clients share four artifacts checked into Git:

### 1. Versioned Tool Registry (`tool-registry/schemas/aci_tool_contract.json`)
Every tool exposed over MCP must declare:
* `name` (exact registry key match)
* `version` (strict `MAJOR.MINOR.PATCH` semver)
* `read_only` (boolean; setting `false` triggers the human review allowlist gate)
* `description` (concise operational guidance)
* `input_schema` (JSON Schema enforced *before* handler execution, typically with `additionalProperties: false`)
* `error_codes` (exhaustive list of stable string error identifiers)

### 2. Pinned Local MCP Transport (`.mcp.json` & `.vscode/mcp.json`)
Client configurations invoke `python3 tool-registry/mcp-servers/reference_mcp_server.py` over `stdio`.
* The server derives `DEFAULT_ROOT` from its own `__file__` location inside the active checkout.
* It deliberately **ignores environment variable root overrides** (such as `ACI_WORKSPACE_ROOT`) so an inherited shell variable can never silently redirect an agent in Worktree A to read or mutate Worktree B.
* At startup, `scrub_environment()` deletes every inherited environment variable outside a minimal OS allowlist (`PATH`, `HOME`, `LANG`, `TMPDIR`, etc.), ensuring `GITHUB_TOKEN` or cloud credentials in a developer's shell never reach tool handlers.

### 3. Deterministic Context Handoffs (`.handoffs/HANDOFF_TEMPLATE.md`)
Instead of relying on 90%+ auto-compaction of a polluted transcript, agents stop at `<= 50%` context utilization and write a four-part state checkpoint:
1. `## Completed (Verified Only)` — backed by an executed verification command.
2. `## Exact State & Artifacts Modified` — relative file paths touched.
3. `## Remaining Queue (Next Agent)` — ordered next actions.
4. `## Active Constraints & "Do Not Touch"` — invariants that must survive session rotation.

### 4. Merge Gate Probes (`make test`, `.github/workflows/ci.yml` & `.gitlab-ci.yml`)
GitHub Actions runs `make bootstrap test` across a multi-OS Python matrix (`ubuntu-latest` Python 3.10 & 3.13; `macos-latest` Python 3.9 & 3.13). GitLab CI runs the same command in `python:3.9`, `python:3.10` and `python:3.13` Linux containers. Any drift between `TOOLS`, `HANDLERS`, `tools/list`, `aci_tool_contract.json`, path gates, or `WRITE_TOOL_ALLOWLIST` fails the build deterministically before merge.

---

## Repository Directory Layout

```text
agentic-ai-engineering-course/
├── .github/workflows/ci.yml          # Multi-OS (Ubuntu/macOS, Python 3.9-3.13) CI gate
├── .gitlab-ci.yml                    # Same gate on GitLab CI (Linux, Python 3.9-3.13)
├── .handoffs/HANDOFF_TEMPLATE.md     # 50% context rotation state template
├── .mcp.json                         # Claude Code project-scoped MCP registration
├── .vscode/
│   ├── mcp.json                      # VS Code MCP registration
│   └── tasks.json                    # One-click verification & console tasks
├── docs/FAILURE_TAXONOMY.md          # Bottom-up 60-second debugging triage tree
├── modules/
│   ├── 01-foundations-and-mental-models/
│   ├── 02-prompt-engineering-8-part/
│   ├── 03-tools-skills-mcp/
│   ├── 04-context-and-50pct-handoffs/
│   ├── 05-harness-architecture-and-verification/
│   └── 06-team-federation-and-identity/
├── tool-registry/
│   ├── mcp-servers/
│   │   ├── aci_gate.py               # realpath + commonpath + O_NOFOLLOW filesystem gate
│   │   └── reference_mcp_server.py   # Stdlib JSON-RPC 2.0 MCP server over stdio
│   ├── probes/
│   │   └── verify_harness.py         # Subprocess black-box harness probe & allowlist gate
│   └── schemas/
│       └── aci_tool_contract.json    # Required schema for every registered tool
├── scripts/publish_wiki.py           # Renders wiki/ for GitHub or GitLab and pushes it
├── wiki/                             # Wiki markdown source for GitHub or GitLab (synced via `make publish-wiki`)
└── Makefile                          # Course command entrypoint
```
