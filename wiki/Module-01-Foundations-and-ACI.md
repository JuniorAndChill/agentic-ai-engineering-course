# Module 01: Foundations, Mental Models & Code vs. ACI

* **Source Directory:** [`modules/01-foundations-and-mental-models/`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/tree/main/modules/01-foundations-and-mental-models)
* **Verification Target:** `make mod1-demo`

---

## 1. GenAI vs. Automation vs. Agency

Before building an agent loop, classify the workload. Most production failures begin by deploying an open-ended agent where a deterministic script belongs.

| Pattern | Control Flow Owner | State & Side Effects | Ideal Workload |
| :--- | :--- | :--- | :--- |
| **GenAI** (Single call) | Caller -> Model -> Caller | Stateless; zero tool execution | Summarizing a PR diff, drafting unit test stubs, classifying log lines |
| **Automation** (Script / DAG) | Fixed in code (`if/else`, Makefile, CI YAML) | Deterministic code owns state transitions | Every branch is known up front (`make test`, schema migrations, release builds) |
| **Agency** (Harnessed loop) | Model selects next tool step until goal or budget cutoff | Harness gates every read/write boundary | Runtime discoveries dictate the next step (root-causing an unfamiliar bug across services) |

**Whiteboard Rule:** If you can draw the exact control-flow graph on a whiteboard before runtime, write a deterministic script—not an agent. Use an agent only when runtime observations determine the next action, and enforce every boundary in deterministic code.

---

## 2. Human APIs vs. Agent-Computer Interfaces (ACI)

REST APIs and CLI tools built for humans often throw raw HTTP 500 responses or multi-frame Python tracebacks because a human engineer can inspect source code and infer how to fix the call.

An LLM is a stateless token predictor: feed it an opaque `FileNotFoundError` or traceback, and it guesses—burning tokens, polluting its context window, and retrying variations like `/app/etc/shadow` or `./../../etc/shadow`.

An **Agent-Computer Interface (ACI)** treats tool responses as structured control signals:

1. **Code-Enforced Boundary:** `resolve_in_workspace()` rejects `../` traversal, absolute paths, and symlink escapes before touching disk—regardless of system prompt wording.
2. **Stable Error Code:** Machine-checkable identifiers (`ERR_BOUNDARY_VIOLATION`, `ERR_NOT_FOUND`, `ERR_TOO_LARGE`) declared up front in the tool registry.
3. **Explicit `next_action`:** One concise, deterministic recovery instruction telling the model what valid input looks like.
4. **Bounded Output Payload:** Hard byte caps (`MAX_READ_BYTES = 64 KiB`) so a single read cannot flood working memory.

### Payload Comparison

**Naive Human API:**
```text
Traceback (most recent call last):
  ...
FileNotFoundError: [Errno 2] No such file or directory: '../../etc/shadow'
```

**Structured ACI Tool Return:**
```json
{
  "ok": false,
  "code": "ERR_BOUNDARY_VIOLATION",
  "message": "Requested path is outside workspace root.",
  "next_action": "Pass a path relative to the workspace root, with no '..' or links that leave it."
}
```

---

## 3. Lab & `[BREAKPOINT]` Walkthrough

1. **Run the passing baseline:**
   ```bash
   make mod1-demo
   ```
   Inspect the side-by-side comparison printed by [`lab/demo_code_vs_aci.py`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/blob/main/modules/01-foundations-and-mental-models/lab/demo_code_vs_aci.py).
2. **Trigger the `[BREAKPOINT]`:**
   Open `modules/01-foundations-and-mental-models/lab/demo_code_vs_aci.py`, find `[BREAKPOINT]`, and delete `"next_action"` from the `ERR_BOUNDARY_VIOLATION` response dictionary.
3. **Observe deterministic failure:**
   Re-run `make mod1-demo`. The check exits with code `1`. Without an explicit `next_action`, an agent lacking prior knowledge of workspace rules enters blind retry loops.
4. **Restore green:**
   Put `"next_action"` back and verify `make mod1-demo` passes.

---

**Next:** [Module 02 — The 8-Part Prompt Contract](Module-02-8-Part-Prompt-Contract)
