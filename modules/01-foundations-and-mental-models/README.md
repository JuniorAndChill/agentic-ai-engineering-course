# Module 01: Foundations, Mental Models & Code vs. ACI

**Lab deliverable:** `make mod1-demo` (`lab/demo_code_vs_aci.py`).

## 1. GenAI vs. Automation vs. Agency

Before wrapping an LLM in a tool loop, check whether you need an agent at all:

| Pattern | Control Flow | State & Side Effects | Use It When |
| :--- | :--- | :--- | :--- |
| **GenAI** (Single call) | Caller -> Model -> Caller | Stateless; zero tool execution | Summarizing a diff, drafting a test case, classifying logs |
| **Automation** (Script / DAG) | Fixed in code (`if/else`, CI YAML) | Deterministic code owns state | Every branch is known ahead of time (`make test`, schema migrations) |
| **Agency** (Harnessed loop) | Model chooses next tool step until goal or budget cutoff | Harness gates every read/write | Path depends on runtime discoveries (triaging an unfamiliar bug across files) |

**Rule of thumb:** If you can draw the exact control-flow graph on a whiteboard before runtime, write a script, not an agent. Reach for an agent only when runtime observations dictate the next step—and keep the *boundaries* deterministic code.

## 2. Human APIs vs. Agent-Computer Interfaces (ACI)

An endpoint built for human developers returns HTTP 500 and a stack trace because a human can inspect the code and infer the fix. A model is a stateless token predictor: give it an opaque traceback and it guesses, burning tokens and retries.

An **ACI tool** treats its return value as a structured control signal:
1. **Boundary in code:** `resolve_in_workspace()` blocks `../` and symlink escapes regardless of what the prompt says.
2. **Stable error code:** `ERR_BOUNDARY_VIOLATION` or `ERR_NOT_FOUND`, declared up front in the tool registry.
3. **Explicit `next_action`:** One sentence telling the model *how to recover* instead of making it guess.
4. **Bounded payload:** Capped output length so one read cannot blow out the context window.

## 3. Run the Baseline & `[BREAKPOINT]`

1. Run the passing baseline from the repo root:
   ```bash
   make mod1-demo
   ```
   Compare the `[NAIVE API]` output (raw `FileNotFoundError` string) against `[ACI TOOL]` (`ok: False`, `code`, `message`, `next_action`).
2. Open `modules/01-foundations-and-mental-models/lab/demo_code_vs_aci.py` and locate `[BREAKPOINT]`.
3. Delete `"next_action"` from the `ERR_BOUNDARY_VIOLATION` dictionary and re-run `make mod1-demo`.
4. The check fails with exit code `1`. Look at the remaining error payload as if you had zero prior knowledge of the workspace layout: without `"Pass a path relative to the workspace root"`, an agent frequently retries `/app/etc/shadow`, `./../../etc/shadow`, or absolute guesses.
5. Restore `"next_action"` and confirm `make mod1-demo` passes.
