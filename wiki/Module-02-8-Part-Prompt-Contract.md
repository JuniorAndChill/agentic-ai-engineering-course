# Module 02: The 8-Part Prompt Contract (Prompts as Typed Interfaces)

* **Source Directory:** [`modules/02-prompt-engineering-8-part/`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/tree/main/modules/02-prompt-engineering-8-part)
* **Interactive Console:** `modules/02-prompt-engineering-8-part/prompt-compiler.html` (`make serve`)
* **Verification Target:** `make mod2-demo`

---

## 1. Prompts Are Typed Interface Specs, Not Pep Talks

Persona flattery (*"You are a world-class 10x staff architect"*) increases stylistic variance without constraining output structure or hallucination risk.

Treat every checked-in system or task prompt as an **8-part typed interface contract**, where each section eliminates a specific class of Turn-1 failure:

| # | Contract Section | Failure Mode When Omitted |
| :--- | :--- | :--- |
| **1** | **Role** | Generic assistant filler instead of domain-specific engineering rigor |
| **2** | **Task** | meandering overview instead of the single concrete decision or artifact required |
| **3** | **Context** | Output optimized for the wrong runtime constraints, stack, or audience |
| **4** | **Inputs** | **Silent hallucination:** model invents missing file contents, schemas, or flags instead of stopping to ask |
| **5** | **Limits (Guardrails)** | Scope creep, fabricated CVEs/metrics, or wasted attempts against hard code gates |
| **6** | **Output Format** | Unstructured prose that downstream parsers or human reviewers must untangle |
| **7** | **Example (Reference)** | Ambiguous field/column semantics even when `Output Format` is named |
| **8** | **Checklist** | First-pass output contradicts `Inputs` or `Limits` without self-audit |

> **Security vs. Efficiency Boundary:** Section `5. Limits (Guardrails)` reduces **wasted tool attempts**, not **blast radius**. Never put security enforcement in `Limits`—filesystem, credential, and write boundaries belong in [Layer 4 code gates](Architecture-and-Core-Contracts).

---

## 2. Fail-Closed `Inputs` Invariant

The single highest-leverage clause in an engineering prompt sits inside **`4. Inputs`**: an explicit **fail-closed STOP rule**. When a required artifact (diff, schema, log snippet, target path) is missing or empty, the prompt contract requires the model to halt and request the missing input rather than guessing plausible paths or fields.

Because prompts in a production agent system are versioned artifacts in Git, you can lint them in CI before any LLM call occurs.

---

## 3. Interactive Prompt Compiler Console

Start the local offline HTTP server:

```bash
make serve
# Open http://127.0.0.1:8080/modules/02-prompt-engineering-8-part/prompt-compiler.html
```

* Switch between **Load Strict Engineering Preset** and **Load Vague "Lazy" Prompt**.
* Uncheck individual contract sections (`Inputs`, `Output Format`, `Example`) to inspect how omissions alter the compiled prompt spec and contract score.

---

## 4. Lab & `[BREAKPOINT]` Walkthrough

1. **Run the passing baseline:**
   ```bash
   make mod2-demo
   ```
   [`lab/verify_prompt_contract.py`](https://github.com/JuniorAndChill/agentic-ai-engineering-course/blob/main/modules/02-prompt-engineering-8-part/lab/verify_prompt_contract.py) validates that all 8 sections exist, carry non-empty specifications, and include a fail-closed `STOP` rule on missing inputs.
2. **Trigger the `[BREAKPOINT]`:**
   Open `modules/02-prompt-engineering-8-part/lab/verify_prompt_contract.py` and locate `[BREAKPOINT]`:
   * Remove the fail-closed `STOP` rule from `"Inputs"`, **or**
   * Empty `"Limits (Guardrails)"` (`""`).
3. **Observe deterministic failure:**
   Re-run `make mod2-demo`. The CI linter exits non-zero and names the broken contract invariant (`inputs_fail_closed` or `all_8_sections_present`).
4. **Restore green:**
   Revert the edit and verify `make mod2-demo` passes.

---

**Next:** [Module 03 — Tools, Skills & MCP](Module-03-Tools-Skills-and-MCP)
