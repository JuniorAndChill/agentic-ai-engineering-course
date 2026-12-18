# Agentic AI Engineering: Deterministic Harnesses for Non-Deterministic Compute

No hype. No buzzwords. You already know how to build distributed systems and debug race conditions. This course treats an LLM as a stateless, probabilistic compute node—and shows you how to wrap it in a deterministic, zero-trust software harness.

## Course Walkthrough (2.5 min)

https://github.com/user-attachments/assets/40238e30-fc7f-4007-a4eb-a039034a3898

> The player above shows on GitHub. On GitLab (or if it doesn't load), open [`docs/course-walkthrough.mp4`](docs/course-walkthrough.mp4), which plays in the file viewer.

## 5-Minute Quickstart (Pick Your Interface)

**Terminal-first:**
```bash
cd agentic-ai-engineering-course   # after cloning or unzipping
make bootstrap
make verify-harness   # Spawns the MCP server over stdio and proves the gates hold
make test             # Every runnable check across Modules 01-06 (what GitHub Actions and GitLab CI run)
```

**VS Code / GUI:**
1. Open this folder in VS Code.
2. Press `Cmd/Ctrl + Shift + P` -> `Tasks: Run Task` -> **`Course: Verify Harness (Probes & Gates)`** (or **`Course: Run All Checks`**).
3. The reference MCP server is pre-registered in `.vscode/mcp.json` (VS Code) and `.mcp.json` (Claude Code).

## Course Architecture
| Module | Core Engineering Focus | Lab Deliverable |
| :--- | :--- | :--- |
| **[01](modules/01-foundations-and-mental-models/README.md)** | GenAI vs. Automation vs. Agency & **Code vs. ACI** | `make mod1-demo` ([guide](modules/01-foundations-and-mental-models/README.md)) |
| **[02](modules/02-prompt-engineering-8-part/README.md)** | **8-Part Prompt Contract** (Prompts as Typed Interfaces) | `make mod2-demo` + [`prompt-compiler.html`](modules/02-prompt-engineering-8-part/prompt-compiler.html) |
| **[03](modules/03-tools-skills-mcp/README.md)** | **Tools, Skills, MCP** & Versioned Tool Registries | `make mcp-smoke` + [attach server & add a tool](modules/03-tools-skills-mcp/README.md) |
| **[04](modules/04-context-and-50pct-handoffs/README.md)** | Context Degradation & **50% Handoff Circuit Breaker** | `make mod4-demo` + [`context-meter.html`](modules/04-context-and-50pct-handoffs/context-meter.html) |
| **[05](modules/05-harness-architecture-and-verification/README.md)** | Workflow Design & **Harness Firing Verification** | `make verify-harness` + live [`telemetry-probe.html`](modules/05-harness-architecture-and-verification/telemetry-probe.html) |
| **[06](modules/06-team-federation-and-identity/README.md)** | **Identity, Zero-Trust Gates** & Team Federation | `make mod6-demo` ([Git worktrees + live MCP isolation](modules/06-team-federation-and-identity/README.md)) |

**Debugging Reference:** [`docs/FAILURE_TAXONOMY.md`](docs/FAILURE_TAXONOMY.md) — bottom-up triage tree separating gate/identity, ACI contract, context rot, and prompt drift.

## Hosting on GitHub or GitLab
The repo works the same on both. CI runs `make bootstrap test` from `.github/workflows/ci.yml` on GitHub and from `.gitlab-ci.yml` on GitLab. `make publish-wiki` pushes `wiki/` to the wiki of whichever host `origin` points at (use `make publish-wiki REMOTE=<name>` for another remote).

## Ground Rules for This Repo
1. **Everything runs locally.** Interactive HTML consoles have zero external CDN dependencies.
2. **Every lab starts wired.** You get a passing baseline plus a marked `[BREAKPOINT]` to break on purpose and watch fail—no blank-screen guesswork. Find them with `grep -rn "\[BREAKPOINT\]" .`
3. **Log handoffs at 50% context.** Run `make new-handoff` and fill in the template before model attention degrades. (50% is a conservative house policy; Module 04 covers the evidence.)
4. **Simulated numbers say so.** Anything in a console that isn't measured from a real run is labelled as simulated.

## License
Released under the [MIT License](LICENSE) — Copyright (c) 2026 Daniel Critchlow Jr.
