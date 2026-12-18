# Failure Taxonomy: Debugging Agent Runs Without Superstition

When an agent run fails, the worst reflex is pasting another paragraph of `IMPORTANT: DO NOT DO X` into the system prompt. That treats every bug as a prompt bug—like trying to fix a missing database foreign key by adding a comment to your API docs.

Triage **bottom-up**, starting at the most deterministic layer (code gates) and ending at the least deterministic layer (prompt prose).

---

## 1. Fast Triage Tree (60-Second Classification)

```
Agent run produced a bad or unsafe outcome
│
├─► 1. Did an unauthorized action execute, a secret leak, or a cross-path/worktree read succeed?
│      YES ──► [LAYER 4: GATE / IDENTITY FAILURE] (Modules 05 & 06)
│              Fix in code (`aci_gate.py`, env scrub, allowlist, worktree root) + add a probe.
│
├─► 2. Did a tool call crash, omit `next_action`, accept bad args, or dump unbounded output?
│      YES ──► [LAYER 3: ACI / TOOL CONTRACT FAILURE] (Modules 01 & 03)
│              Fix `input_schema`, error code + `next_action`, or byte cap in `tool-registry/`.
│
├─► 3. Did quality degrade as the session grew (forgot earlier rules, re-read files, looped), or is context past the 50% policy line?
│      YES ──► [LAYER 2: CONTEXT DEGRADATION] (Module 04)
│              Stop arguing in chat. Cut a `.handoffs/` checkpoint (<= 50% window) and rotate.
│
└─► 4. Does a fresh session with clean tool calls still miss format, scope, or edge cases?
       YES ──► [LAYER 1: PROMPT CONTRACT FAILURE] (Module 02)
               Audit the 8-part contract: missing Limits, Output Format, Example, or stop-on-missing-input rule.
```

```mermaid
flowchart TD
    Start["Agent Failure Observed"] --> Q1{"1. Security / scope boundary crossed or secret exposed?"}
    Q1 -->|Yes| L4["Layer 4: Gate & Identity Bug (Mod 05-06)"]
    Q1 -->|No| Q2{"2. Tool returned raw error, no next_action, or huge payload?"}
    Q2 -->|Yes| L3["Layer 3: ACI & Tool Contract Bug (Mod 01, 03)"]
    Q2 -->|No| Q3{"3. Quality degraded as the session grew, or context past 50% policy?"}
    Q3 -->|Yes| L2["Layer 2: Context Rot (Mod 04)"]
    Q3 -->|No| L1["Layer 1: Prompt Contract Drift (Mod 02)"]
```

---

## 2. Layer-by-Layer Runbook

| Layer | Signature Symptoms | Anti-Pattern Reflex (Don't) | Deterministic Fix (Do) | Course Proof |
| :--- | :--- | :--- | :--- | :--- |
| **4. Gate & Identity** | Agent reads outside repo via symlink, inherits shell `GITHUB_TOKEN`, or touches sibling agent's files. | Telling the model *"Never access files outside the repo or use env tokens."* | Enforce `realpath` + `commonpath` + `O_NOFOLLOW`, scrub `os.environ` to an allowlist, isolate Git worktrees, and assert in `verify_harness.py`. | `make verify-harness` & `make mod6-demo` |
| **3. ACI & Tool Contract** | Agent hallucinates flags, retries the same failing path 5 times, or blows its context on a 4 MB log read. | Expanding the system prompt with 50 lines of tool usage caveats. | Enforce `input_schema` (`additionalProperties: false`), cap reads (`MAX_READ_BYTES`), and return `{code, message, next_action}` with `isError: true`. | `make mod1-demo` & `make mcp-smoke` |
| **2. Context Degradation** | Works on turn 4, ignores guardrails on turn 30; re-opens files; misses facts buried in middle tool outputs. | Pasting *"REMEMBER THE RULES ABOVE"* into the 40th chat turn. | Trip the 50% circuit breaker, write verified state to `.handoffs/`, and start a fresh session seeded only with the handoff + target files. | `make mod4-demo` & `context-meter.html` |
| **1. Prompt Contract** | Fresh session invents file paths, returns prose instead of a diff/table, or guesses when inputs are missing. | Tweaking adjectives (*"You are a 10x world-class genius coder"*). | Treat the prompt as an 8-part typed interface: explicit `Inputs` (with a STOP rule), `Limits`, `Output Format`, `Example`, and `Checklist`. | `make mod2-demo` & `prompt-compiler.html` |

---

## 3. Diagnostic Checklist Before Merging a Fix

1. **Can code make the bad state unrepresentable?** If yes, it belongs in **Layer 4 (Gate)** or **Layer 3 (ACI)**—never in a prompt.
2. **Did you write a failing probe first?** A gate or ACI fix without a failing test in `verify_harness.py` or `smoke_test()` will silently regress.
3. **Is the failure reproducible at Turn 1?**
   - **No (only fails late in long sessions):** You have a **Layer 2 (Context)** problem—shrink tool output payloads or enforce the 50% handoff cutoff.
   - **Yes (fails immediately on clean context with valid tools):** You have a **Layer 1 (Prompt Contract)** specification gap—run the prompt k >= 3 times against a fixed input after tightening the missing contract section.
