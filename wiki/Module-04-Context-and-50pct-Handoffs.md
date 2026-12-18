# Module 04: Context Degradation & the 50% Handoff Circuit Breaker

* **Source Directory:** [`modules/04-context-and-50pct-handoffs/`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/tree/main/modules/04-context-and-50pct-handoffs)
* **Interactive Console:** `modules/04-context-and-50pct-handoffs/context-meter.html` (`make serve`)
* **Verification Target:** `make mod4-demo`
* **Handoff Generator:** `make new-handoff`

---

## 1. Advertised Context Window != Reliable Working Memory

A 200k-token context window specifies an **addressable buffer ceiling**, not uniform recall or instruction fidelity across all 200k tokens. Two failure mechanisms degrade agent runs well before hitting `max_tokens`:

1. **Mid-Context Dilution ("Context Rot"):** Attention and constraint adherence drop sharply when critical facts or invariants sit buried in the middle of a long transcript rather than at the prompt head or most recent turn (*Lost in the Middle*, Liu et al., 2023; *Context Rot*, Chroma, 2025).
2. **Transcript Noise Accumulation:** Unbounded log dumps, lockfiles, and failed tool retries remain in conversation history, competing for attention weights on every subsequent reasoning step.

---

## 2. Why a `<= 50%` Circuit Breaker Policy?

`50%` is a deliberate **house engineering policy** (tunable against task-specific evals), designed to prevent late-session failure:

```mermaid
sequenceDiagram
    participant A1 as Agent Session 1
    participant H as .handoffs/handoff-TS.md
    participant Gate as verify_handoff_gate.py
    participant A2 as Agent Session 2 (Fresh)

    Note over A1: Context hits <= 50% cutoff while rules are still intact
    A1->>H: Write verified state, touched files, queue & invariants
    Gate->>H: Validate 4 required sections + executed verification proof
    H->>A2: Seed fresh session (~10-15% context utilization)
```

* **High-fidelity serialization:** You capture state while the outgoing agent still remembers active constraints accurately—rather than waiting for 90%+ auto-compaction to summarize an already-corrupted transcript.
* **Clean cold boot:** The incoming session starts at ~10–15% context utilization seeded *only* with verified state, exact file paths, and the immediate next action.

---

## 3. Anatomy of a Valid Handoff (`.handoffs/HANDOFF_TEMPLATE.md`)

Generate a timestamped handoff artifact with:

```bash
make new-handoff
# Creates .handoffs/handoff-YYYYMMDD-HHMMSS.md
```

Every handoff file is validated by `make mod4-demo` and requires four sections without unfilled placeholders:

| Required Heading | Engineering Rule |
| :--- | :--- |
| `## Completed (Verified Only)` | Must cite an executed verification command (`make test`, `pytest`, `make verify-harness`)—never *"should work"* |
| `## Exact State & Artifacts Modified` | Explicit workspace-relative paths and summary of modifications so the next agent skips blind repo discovery |
| `## Remaining Queue (Next Agent)` | Ordered action queue where item `1` is the immediate concrete edit or command |
| `## Active Constraints & "Do Not Touch"` | Invariants that must survive session rotation (offline HTML, gates in code, Python 3.9 floor) |

---

## 4. Lab & `[BREAKPOINT]` Walkthrough

1. **Inspect the visual meter (optional):**
   Run `make serve` and open `http://127.0.0.1:8080/modules/04-context-and-50pct-handoffs/context-meter.html`.
2. **Run the passing baseline:**
   ```bash
   make mod4-demo
   ```
3. **Trigger the `[BREAKPOINT]`:**
   Open [`modules/04-context-and-50pct-handoffs/lab/verify_handoff_gate.py`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/blob/main/modules/04-context-and-50pct-handoffs/lab/verify_handoff_gate.py) and locate `[BREAKPOINT]`:
   * Raise `HANDOFF_CUTOFF_PCT = 50` to `95` (allowing sessions to drift into high-context degradation), **or**
   * Delete the executed verification command from `SAMPLE_HANDOFF`.
   *(Note: Running `make new-handoff` without filling in template placeholders will also fail `repo_handoffs_valid`—an unfilled template is rejected by design.)*
4. **Observe deterministic failure & restore:**
   Re-run `make mod4-demo` to see exit code `1`, then restore `HANDOFF_CUTOFF_PCT = 50` (and remove any scratch unfilled handoff file) to confirm green.

---

**Next:** [Module 05 — Harness Verification](Module-05-Harness-Verification)
