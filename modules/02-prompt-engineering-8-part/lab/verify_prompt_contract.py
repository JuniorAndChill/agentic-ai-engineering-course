"""Module 02 Lab: Lint an 8-part prompt contract as a typed interface.

Checks structural invariants before spending a single inference token:
all 8 contract sections exist, Inputs defines a fail-closed STOP condition when
context is missing, Limits states explicit negative constraints, and Example
matches the structured Output Format.
"""
import re
import sys

REQUIRED_SECTIONS = (
    "Role",
    "Task",
    "Context",
    "Inputs",
    "Limits (Guardrails)",
    "Output Format",
    "Example (Reference)",
    "Checklist",
)

BASELINE_CONTRACT = {
    "Role": "You are a principal distributed-systems engineer auditing zero-trust tool harnesses.",
    "Task": "Identify race conditions and missing sandbox checks in the provided MCP tool handler.",
    "Context": "Audience: Staff/Senior backend engineers. Goal: Merge-safe remediation PR with zero regressions.",
    # [BREAKPOINT] Module 02 exercise: replace the Inputs line below with
    # "Diff attached below." (dropping the STOP-on-missing-context rule), or set
    # "Limits (Guardrails)" to "", then run `make mod2-demo` and watch it FAIL.
    "Inputs": "Diff attached below. If required file context or schemas are missing, STOP and ask before editing.",
    "Limits (Guardrails)": "Do not invent file paths, CVEs, or metrics. Never weaken auth or bypass path traversal checks.",
    "Output Format": "Markdown table: Severity | File:Line | Failure Mode | Deterministic Fix.",
    "Example (Reference)": "| HIGH | server.py:42 | Unchecked symlink traversal | Resolve realpath inside workspace root |",
    "Checklist": "Before replying, verify: every claim maps to Inputs, Limits hold, and Output Format matches.",
}

LAZY_PROMPT = {
    "Task": "fix this mcp server stuff",
}


def compile_markdown(spec: dict) -> str:
    return "\n\n".join(f"## {sec}\n{spec[sec].strip()}" for sec in REQUIRED_SECTIONS if spec.get(sec, "").strip())


def lint_contract(spec: dict) -> list:
    errors = []
    missing = [s for s in REQUIRED_SECTIONS if not isinstance(spec.get(s), str) or not spec[s].strip()]
    if missing:
        errors.append(f"all_8_sections_present: missing {missing}")
        return errors

    if not re.search(r"\b(stop|halt|abort|ask before)\b", spec["Inputs"], re.IGNORECASE):
        errors.append("inputs_fail_closed: Inputs must tell the model to STOP/ask when required context is missing")

    if not re.search(r"\b(do not|don't|never|must not)\b", spec["Limits (Guardrails)"], re.IGNORECASE):
        errors.append("limits_negative_constraints: Limits must state explicit prohibitions ('do not' / 'never')")

    fmt = spec["Output Format"].lower()
    example = spec["Example (Reference)"]
    if "table" in fmt and "|" not in example:
        errors.append("format_example_alignment: Output Format asks for a table, but Example contains no '|' columns")
    elif "json" in fmt and "{" not in example:
        errors.append("format_example_alignment: Output Format asks for JSON, but Example contains no '{...}' object")

    return errors


def main() -> None:
    print("=== MOD 02: 8-PART PROMPT CONTRACT VERIFICATION ===")
    lazy_errors = lint_contract(LAZY_PROMPT)
    assert lazy_errors, "Lazy prompt must not pass the 8-part contract gate."
    print(f"[REJECTED LAZY PROMPT] -> {lazy_errors[0]}")

    baseline_errors = lint_contract(BASELINE_CONTRACT)
    if baseline_errors:
        for err in baseline_errors:
            print(f"[FAIL] {err}")
        sys.exit(1)

    compiled = compile_markdown(BASELINE_CONTRACT)
    print(f"[COMPILED] 8/8 sections active (~{round(len(compiled) / 4)} est. tokens)")
    print("[PASS] Prompt contract satisfies all 8 sections, fail-closed Inputs, negative Limits, and Format/Example alignment.")


if __name__ == "__main__":
    main()
