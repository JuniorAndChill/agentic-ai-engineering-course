# Agentic AI Engineering

**Deterministic Harnesses for Non-Deterministic Compute**

This wiki documents the architecture, engineering contracts, interactive labs, and debugging playbooks for the [`agentic-ai-engineering-course`](https://github.com/JuniorAndChill/agentic-ai-engineering-course) repository.

The core thesis is simple: treat an LLM as a **stateless, probabilistic compute node** and wrap it in a **deterministic, zero-trust software harness**. Security boundaries, schema contracts, context rotation cutoffs, and workspace isolation belong in executable code and CI probes—never in prompt prose.

---

## System Overview

```mermaid
flowchart LR
    Human["Human Principal (Intent & Merge Review)"] --> Git["Git Worktree Checkout"]
    Git --> Harness["Client Harness (Claude Code / VS Code / CLI)"]
    Harness <-->|"JSON-RPC 2.0 (stdio)"| MCP["Reference MCP Server (Scrubbed Env)"]
    MCP --> Gate["ACI Path & Schema Gate (realpath + O_NOFOLLOW)"]
    Gate --> FS["Workspace Files (Bounded <= 64 KiB)"]
    Probe["CI & Local Probes (make test)"] -.->|"Verifies"| MCP
    Probe -.->|"Verifies"| Handoff["50% Context Handoffs (.handoffs/)"]
```

---

## Start Here

1. **[Quickstart & Setup](Quickstart-and-Setup)** — Bootstrap prerequisites (Python 3.9+, Git), run `make verify-harness` and `make test`, attach Claude Code or VS Code, and serve the offline HTML consoles.
2. **[Architecture & Core Contracts](Architecture-and-Core-Contracts)** — Understand the four repository contracts that let engineers bring their own client UI without drifting on safety or quality.
3. **[Failure Taxonomy & Runbook](Failure-Taxonomy-and-Debugging-Runbook)** — Triage bad agent runs bottom-up in 60 seconds (Gate/Identity -> ACI Contract -> Context Rot -> Prompt Drift).

---

## Curriculum Map

| Module | Wiki Guide | Core Engineering Focus | Verification Command |
| :--- | :--- | :--- | :--- |
| **01** | [Foundations & ACI](Module-01-Foundations-and-ACI) | GenAI vs. Automation vs. Agency; Human APIs vs. Agent-Computer Interfaces (ACI) | `make mod1-demo` |
| **02** | [8-Part Prompt Contract](Module-02-8-Part-Prompt-Contract) | Prompts as typed interfaces with fail-closed `Inputs` and CI linting | `make mod2-demo` |
| **03** | [Tools, Skills & MCP](Module-03-Tools-Skills-and-MCP) | Stdlib JSON-RPC 2.0 MCP stdio server, versioned schemas, structured recovery | `make mcp-smoke` |
| **04** | [Context & 50% Handoffs](Module-04-Context-and-50pct-Handoffs) | Mid-context dilution, 50% circuit breaker policy, verified state snapshots | `make mod4-demo` |
| **05** | [Harness Verification](Module-05-Harness-Verification) | Subprocess black-box gate probes, symlink escape tests, JSONL telemetry | `make verify-harness` |
| **06** | [Team Federation & Identity](Module-06-Team-Federation-and-Identity) | Principal vs. workload identity, `git worktree` isolation, `WRITE_TOOL_ALLOWLIST` | `make mod6-demo` |

---

## Repository Ground Rules

1. **Zero external runtime dependencies:** Every Python lab, MCP server, and CI probe uses the Python 3.9+ standard library. Every interactive HTML console runs offline with zero external CDNs.
2. **Every lab starts wired with a `[BREAKPOINT]`:** Baseline checks pass out of the box. Each module marks an exact `[BREAKPOINT]` in source code so you can break an invariant on purpose, watch the deterministic probe catch it, and restore green.
3. **Rotate sessions at `<= 50%` context:** Run `make new-handoff` before model constraint adherence degrades.
4. **Honest telemetry:** Simulated metrics in learning consoles are explicitly labeled as simulated; live probe views read real JSONL output from `logs/harness_telemetry.jsonl`.
