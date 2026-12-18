# Module 02: The 8-Part Prompt Contract (Prompts as Typed Interfaces)

**Lab deliverables:** `prompt-compiler.html` (interactive offline compiler) + `make mod2-demo` (`lab/verify_prompt_contract.py`).

## 1. Prompts Are Interface Specs, Not Pep Talks

Persona fluff (*"You are a world-class 10x thinker"*) adds variance without bounding output space. Treat a system or task prompt as an **8-part typed contract** where each section eliminates a specific failure mode:

| # | Section | What Breaks When You Omit It |
| :--- | :--- | :--- |
| **1** | **Role** | Model defaults to generic assistant tone instead of domain-specific rigor |
| **2** | **Task** | Broad summary instead of the single concrete engineering decision needed |
| **3** | **Context** | Output pitched at the wrong audience or optimizing for the wrong tradeoff |
| **4** | **Inputs** | **Silent hallucination:** model invents missing files/schemas instead of stopping to ask |
| **5** | **Limits (Guardrails)** | Scope creep, fabricated metrics/CVEs, or unnecessary attempts against code gates |
| **6** | **Output Format** | Free-form prose that downstream parsers or reviewers have to untangle by hand |
| **7** | **Example (Reference)** | Ambiguous column/field interpretation even when `Output Format` is named |
| **8** | **Checklist** | Unverified claims that contradict `Inputs` or `Limits` on the first pass |

> **Boundary reminder:** `5. Limits` reduces wasted *attempts*, not blast radius. Never rely on `Limits` for security—filesystem, env, and write boundaries belong in code (`tool-registry/`).

## 2. Inspect Drift in the Interactive Console

Launch the offline HTTP server (or open `prompt-compiler.html` directly in a browser):
```bash
make serve
# Open http://127.0.0.1:8080/modules/02-prompt-engineering-8-part/prompt-compiler.html
```
Toggle between **Load Strict Engineering Preset** and **Load Vague "Lazy" Prompt**, uncheck individual gates (`Inputs`, `Output Format`, `Example`), and inspect the compiled markdown payload.

## 3. `[BREAKPOINT]` Exercise: Lint the Prompt Contract in CI

Prompts checked into a repo can be linted like schemas before they ever hit a model:

1. Run the passing baseline:
   ```bash
   make mod2-demo
   ```
2. Open `modules/02-prompt-engineering-8-part/lab/verify_prompt_contract.py` and follow the `[BREAKPOINT]` comment: remove the fail-closed `STOP` rule in `"Inputs"` (or set `"Limits (Guardrails)"` to `""`).
3. Re-run `make mod2-demo`. The contract linter fails and names the violated invariant (`inputs_fail_closed` or `all_8_sections_present`).
4. Restore the baseline line and confirm `make mod2-demo` is green.
