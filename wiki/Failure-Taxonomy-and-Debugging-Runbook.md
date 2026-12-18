# Failure Taxonomy and Debugging Runbook

* **Canonical Repo Doc:** [`docs/FAILURE_TAXONOMY.md`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/blob/main/docs/FAILURE_TAXONOMY.md)

When an agent run produces a bad or unsafe result, the most common anti-pattern is pasting another `CRITICAL: NEVER DO X` paragraph into the system prompt. Treating every failure as a prompt bug is like fixing a missing database foreign key by adding a warning comment to your API docs.

**Always triage bottom-up**—starting at the most deterministic layer (code gates) and moving up to prompt prose only after proving code gates, ACI schemas, and context freshness are healthy.

---

## 1. 60-Second Triage Decision Tree

```mermaid
flowchart TD
    Start["Agent Failure Observed"] --> Q1{"1. Security / scope boundary crossed or secret exposed?"}
    Q1 -->|Yes| L4["Layer 4: Gate & Identity Failure (Modules 05 & 06)"]
    Q1 -->|No| Q2{"2. Tool crashed, omitted next_action, accepted bad args, or dumped huge output?"}
    Q2 -->|Yes| L3["Layer 3: ACI & Tool Contract Failure (Modules 01 & 03)"]
    Q2 -->|No| Q3{"3. Quality degraded mid-session, looped, or passed 50% context cutoff?"}
    Q3 -->|Yes| L2["Layer 2: Context Degradation (Module 04)"]
    Q3 -->|No| L1["Layer 1: Prompt Contract Drift (Module 02)"]
```

---

## 2. Layer-by-Layer Runbook

### Layer 4: Gate & Identity Failure ([Module 05](Module-05-Harness-Verification) & [Module 06](Module-06-Team-Federation-and-Identity))
* **Signature Symptoms:** Agent reads outside the repo via symlink, inherits shell `GITHUB_TOKEN`, collides with a concurrent agent's dirty files, or registers a write tool silently.
* **Anti-Pattern (Don't):** Add *"Never access files outside the repo or read environment variables"* to the prompt.
* **Deterministic Fix (Do):**
  1. Enforce `os.path.realpath` + `os.path.commonpath` + `O_NOFOLLOW` in [`aci_gate.py`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/blob/main/tool-registry/mcp-servers/aci_gate.py).
  2. Strip ambient secrets via `scrub_environment()` in [`reference_mcp_server.py`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/blob/main/tool-registry/mcp-servers/reference_mcp_server.py).
  3. Isolate concurrent agents in separate `git worktree` checkouts and gate write tools behind `WRITE_TOOL_ALLOWLIST`.
  4. Reproduce with a failing probe in `make verify-harness` or `make mod6-demo` before merging the fix.

### Layer 3: ACI & Tool Contract Failure ([Module 01](Module-01-Foundations-and-ACI) & [Module 03](Module-03-Tools-Skills-and-MCP))
* **Signature Symptoms:** Agent hallucinates tool flags, retries the exact same failing path 5 times in a row, or blows out its context window reading a multi-megabyte file.
* **Anti-Pattern (Don't):** Expand the system prompt with 50 lines of tool usage caveats.
* **Deterministic Fix (Do):**
  1. Tighten `input_schema` (`additionalProperties: false`, explicit `required` fields).
  2. Cap output size (`MAX_READ_BYTES = 64 KiB`).
  3. Return `{ok: false, code, message, next_action}` with `isError: true` so the model gets an exact recovery instruction.
  4. Verify with `make mod1-demo` and `make mcp-smoke`.

### Layer 2: Context Degradation ([Module 04](Module-04-Context-and-50pct-Handoffs))
* **Signature Symptoms:** Agent obeys constraints on Turn 4, forgets them by Turn 30, re-reads files it already inspected, or misses facts buried in middle tool outputs.
* **Anti-Pattern (Don't):** Argue in chat or paste *"REMEMBER THE RULES ABOVE"* at Turn 40.
* **Deterministic Fix (Do):**
  1. Enforce the `<= 50%` context circuit breaker.
  2. Stamp a checkpoint (`make new-handoff`) containing only verified completed items, modified paths, ordered next actions, and active constraints.
  3. Boot a fresh session at ~10–15% context seeded solely with the handoff file and target files.
  4. Validate with `make mod4-demo`.

### Layer 1: Prompt Contract Drift ([Module 02](Module-02-8-Part-Prompt-Contract))
* **Signature Symptoms:** Even on **Turn 1 of a fresh session** with clean ACI tools, the model invents missing inputs, drifts out of scope, or returns prose instead of the requested table/diff.
* **Anti-Pattern (Don't):** Tweak persona adjectives (*"Act as a brilliant senior principal engineer"*).
* **Deterministic Fix (Do):**
  1. Audit all 8 sections of the prompt contract (`Role`, `Task`, `Context`, `Inputs`, `Limits`, `Output Format`, `Example`, `Checklist`).
  2. Ensure `4. Inputs` contains a fail-closed `STOP` rule when required artifacts are absent.
  3. Lint the prompt contract in CI (`make mod2-demo`) and test `k >= 3` runs against fixed inputs.

---

## 3. Pre-Merge Diagnostic Checklist

Before merging any harness or prompt fix, answer three questions:

1. **Can deterministic code make the bad state unrepresentable?**
   If yes, the fix belongs in **Layer 4** or **Layer 3**—never in a prompt.
2. **Did you write a failing probe first?**
   Any gate or ACI bug fixed without an automated check in `verify_harness.py` or `smoke_test()` will regress silently.
3. **Does the failure reproduce on Turn 1 of a clean session?**
   * **No (only appears late in long sessions):** Fix **Layer 2** (shrink tool outputs, rotate at `<= 50%` context).
   * **Yes (reproduces immediately with clean context and valid tools):** Fix **Layer 1** (tighten the missing section of the 8-part prompt contract).
