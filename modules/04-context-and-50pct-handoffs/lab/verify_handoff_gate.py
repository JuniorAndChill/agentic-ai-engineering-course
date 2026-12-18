"""Module 04 Lab: 50% context circuit breaker and handoff contract gate.

Two parts:
1. Simulates a harness loop with fixed per-turn token costs and checks that the
   breaker trips once context crosses HANDOFF_CUTOFF_PCT (50% house policy).
   The costs are illustrative, not measured from a real model.
2. Validates handoff artifacts against `.handoffs/HANDOFF_TEMPLATE.md`: the
   built-in sample AND every real handoff committed in `.handoffs/`, so the repo
   is held to the rule it teaches.
"""
import glob
import os
import re
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
HANDOFFS_DIR = os.path.join(REPO_ROOT, ".handoffs")
TEMPLATE_PATH = os.path.join(HANDOFFS_DIR, "HANDOFF_TEMPLATE.md")

WINDOW_TOKENS = 100_000
# [BREAKPOINT] Module 04 exercise: raise HANDOFF_CUTOFF_PCT from 50 to 95
# (disabling the 50% circuit breaker), then run `make mod4-demo` and watch
# `breaker_trips_by_50pct` FAIL as the loop drifts to 76% unrotated.
HANDOFF_CUTOFF_PCT = 50

REQUIRED_HEADINGS = (
    "## Completed (Verified Only)",
    "## Exact State & Artifacts Modified",
    "## Remaining Queue (Next Agent)",
    '## Active Constraints & "Do Not Touch"',
)

SAMPLE_HANDOFF = """# HANDOFF: Module 04 Circuit Breaker Check

- **Timestamp:** 2026-12-18 17:40
- **Context Utilization at Cutoff:** 48% (Target hard stop: <= 50%)
- **Active Branch / Worktree:** `main`

## Completed (Verified Only)
- [x] Enforced realpath containment gate — Verification command/output: `make verify-harness` (14/14 PASS)

## Exact State & Artifacts Modified
- `tool-registry/mcp-servers/aci_gate.py` — Added `read_regular_file_bounded` with `O_NOFOLLOW`

## Remaining Queue (Next Agent)
1. Run `make mod6-demo` to verify isolated Git worktrees
2. Open PR for human principal review

## Active Constraints & "Do Not Touch"
- Zero external CDN dependencies in HTML files.
- Keep zero-trust gates enforced in code (not prompt text).
"""


def validate_handoff_markdown(md: str) -> list:
    errors = []
    for heading in REQUIRED_HEADINGS:
        if heading not in md:
            errors.append(f"missing heading: {heading}")
    # Accepts "48%" and estimates like "~48%"; rejects prose like "under 50%".
    m = re.search(r"Context Utilization at Cutoff:\*\*\s*~?\s*(\d+)\s*%", md)
    if not m:
        errors.append("missing numeric 'Context Utilization at Cutoff: NN%'")
    elif int(m.group(1)) > 55:
        errors.append(f"handoff written too late ({m.group(1)}% > 55% grace ceiling)")
    completed_block = md.split("## Completed (Verified Only)")[-1].split("## ")[0] if "## Completed (Verified Only)" in md else ""
    if "`" not in completed_block or "`. . .`" in completed_block or "`...`" in completed_block:
        errors.append("completed items must cite a concrete verification command in backticks")
    return errors


def simulate_harness_loop(cutoff_pct: int) -> tuple:
    """Replay a deterministic sequence of tool turns against the circuit breaker."""
    turn_costs = [12_000, 14_000, 13_000, 15_000, 22_000]  # cumulative: 12%, 26%, 39%, 54% -> trip!
    used = 0
    tripped_at_pct = None
    for idx, tokens in enumerate(turn_costs, start=1):
        used += tokens
        pct = round(used * 100 / WINDOW_TOKENS)
        if pct > cutoff_pct:
            tripped_at_pct = pct
            break
    resumed_pct = 14 if tripped_at_pct is not None else round(used * 100 / WINDOW_TOKENS)
    return tripped_at_pct, resumed_pct


def main() -> None:
    print("=== MOD 04: 50% CONTEXT CIRCUIT BREAKER & HANDOFF GATE ===")
    with open(TEMPLATE_PATH, encoding="utf-8") as f:
        template_text = f.read()

    checks = []
    checks.append(("template_has_required_headings", all(h in template_text for h in REQUIRED_HEADINGS)))
    checks.append(("template_placeholder_rejected", bool(validate_handoff_markdown(template_text))))

    handoff_errors = validate_handoff_markdown(SAMPLE_HANDOFF)
    checks.append(("valid_handoff_accepted", not handoff_errors))

    # Every real handoff in the repo must pass the same gate the sample does.
    real = sorted(p for p in glob.glob(os.path.join(HANDOFFS_DIR, "*.md")) if p != TEMPLATE_PATH)
    bad = {}
    for path in real:
        with open(path, encoding="utf-8") as f:
            errs = validate_handoff_markdown(f.read())
        if errs:
            bad[os.path.basename(path)] = errs
    checks.append(("repo_handoffs_valid", not bad))

    tripped_pct, resumed_pct = simulate_harness_loop(HANDOFF_CUTOFF_PCT)
    # Policy: breaker must trip as soon as a turn pushes context past 50% (at 54%), never drifting to >= 70%.
    checks.append(("breaker_trips_by_50pct", tripped_pct is not None and tripped_pct <= 60 and resumed_pct <= 20))

    for name, ok in checks:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}")
    for fname, errs in bad.items():
        print(f"       {fname}: {'; '.join(errs)}")
    print(f"[INFO] Validated {len(real)} committed handoff(s) in .handoffs/")
    if not all(ok for _, ok in checks):
        if tripped_pct is None or tripped_pct > 60:
            print(f"[FAIL] Circuit breaker cutoff={HANDOFF_CUTOFF_PCT}% allowed unrotated context drift (tripped_at={tripped_pct}%).")
        sys.exit(1)
    print(f"[PASS] Breaker tripped at {tripped_pct}% (cutoff={HANDOFF_CUTOFF_PCT}%), verified handoff schema, and rotated session to {resumed_pct}%.")


if __name__ == "__main__":
    main()
