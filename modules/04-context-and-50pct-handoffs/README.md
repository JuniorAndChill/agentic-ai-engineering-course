# Module 04: Context Degradation & the 50% Handoff Circuit Breaker

**Lab deliverables:** `context-meter.html` (interactive meter) + `make mod4-demo` (`lab/verify_handoff_gate.py`) + `make new-handoff`.

## 1. Advertised Context Window != Reliable Working Memory

A 200k-token context window is an **addressable buffer limit**, not a guarantee of uniform recall across all 200k tokens. Two mechanisms degrade agent reliability long before `max_tokens`:

1. **Mid-context dilution:** Retrieval and constraint adherence drop when key facts sit buried in the middle of a growing transcript rather than at the head or tail (Liu et al., *"Lost in the Middle"*, 2023; Chroma, *"Context Rot"*, 2025).
2. **Noisy tool transcripts:** Unbounded stack traces, lockfiles, and failed retry loops stay in history and compete for attention on every subsequent turn.

### Why a 50% Circuit Breaker?
`50%` is a conservative **house engineering policy**, not a universal physical constant (tune it against your own task evals). Cutting off at `<= 50%` guarantees two things:
- You write the handoff **while the model still remembers active constraints accurately**, rather than waiting for 90%+ auto-compaction to summarize an already-degraded transcript.
- The incoming agent boots at **~10–15% context** with only verified facts, modified file paths, and the next concrete queue item.

## 2. Anatomy of a Deterministic Handoff (`.handoffs/HANDOFF_TEMPLATE.md`)

Run `make new-handoff` to stamp a fresh file in `.handoffs/`. Every handoff acts as a state snapshot between stateless workers and requires four sections:

| Section | Rule |
| :--- | :--- |
| `## Completed (Verified Only)` | Only work backed by an executed command (`make test`, `pytest`, `curl`), never *"should work"* |
| `## Exact State & Artifacts Modified` | Explicit relative paths and what changed so the next session skips blind repo discovery |
| `## Remaining Queue (Next Agent)` | Ordered concrete actions—first item is the immediate next command or edit |
| `## Active Constraints & "Do Not Touch"` | Invariants that must survive session rotation (offline HTML, gates in code, Python floor) |

## 3. Interactive Meter & `[BREAKPOINT]` Exercise

1. Optional visual walkthrough: run `make serve` and open `http://127.0.0.1:8080/modules/04-context-and-50pct-handoffs/context-meter.html`.
2. Run the automated circuit-breaker & handoff gate check:
   ```bash
   make mod4-demo
   ```
3. Open `modules/04-context-and-50pct-handoffs/lab/verify_handoff_gate.py` and locate `[BREAKPOINT]`:
   - Change `HANDOFF_CUTOFF_PCT = 50` to `95` (letting the session drift into high-context rot without rotating), **or** remove the verification command from `SAMPLE_HANDOFF`.
4. Run `make mod4-demo` and watch the circuit-breaker / handoff validator fail with exit code `1`.
   - The breaker half is a simulation with fixed per-turn token costs, not a measurement of a real model.
   - `repo_handoffs_valid` also checks every real handoff in `.handoffs/`. A fresh `make new-handoff` file fails it until you fill in the placeholders, which is the point: an unfilled handoff isn't a handoff.
5. Restore `HANDOFF_CUTOFF_PCT = 50` and re-run `make mod4-demo` to confirm green.
