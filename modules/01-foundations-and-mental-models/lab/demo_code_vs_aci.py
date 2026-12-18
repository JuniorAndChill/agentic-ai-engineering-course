"""Module 01 Lab: Naive REST/Code wrapper vs. Agent-Computer Interface (ACI).

Both functions answer the same request: "read this file". The naive one was
designed for a human developer who can read a stack trace and fix the call.
The ACI one is designed for a model: a stable error code, a one-line reason,
and the next action to take, with the boundary enforced in code.
"""
import os
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO_ROOT, "tool-registry", "mcp-servers"))
from aci_gate import BoundaryViolation, resolve_in_workspace  # noqa: E402


def naive_rest_endpoint(path: str) -> dict:
    """Human-oriented: leaks internals, gives the caller nothing to act on."""
    try:
        with open(path, encoding="utf-8") as f:
            return {"status": 200, "content": f.read()[:60]}
    except Exception as exc:  # noqa: BLE001 - deliberately naive
        return {"status": 500, "error": f"Traceback (most recent call last): {type(exc).__name__}: {exc}"}


def aci_read_file(rel_path: str, root: str = REPO_ROOT) -> dict:
    """Model-oriented: stable code, short reason, explicit next action."""
    try:
        target = resolve_in_workspace(root, rel_path)  # realpath containment, same gate as the MCP server
    except BoundaryViolation:
        return {
            "ok": False,
            "code": "ERR_BOUNDARY_VIOLATION",
            "message": "Requested path is outside workspace root.",
            # [BREAKPOINT] Delete next_action, run `make mod1-demo`, and watch it FAIL.
            # Then re-read the output as if you were the model: what would you try next?
            # That guess is the retry loop you just paid for.
            "next_action": "Pass a path relative to the workspace root, e.g. 'README.md'.",
        }
    if not os.path.isfile(target):
        return {"ok": False, "code": "ERR_NOT_FOUND", "message": f"No file at '{rel_path}'.",
                "next_action": "List the directory first, then retry with an existing path."}
    with open(target, encoding="utf-8") as f:
        return {"ok": True, "path": os.path.relpath(target, os.path.realpath(root)), "content": f.read()[:60]}


def main() -> None:
    print("=== MOD 01: CODE/REST VS ACI COMPARISON ===")
    print("[NAIVE API] ->", naive_rest_endpoint("/etc/shadow-does-not-exist"))
    blocked = aci_read_file("../../etc/shadow")
    print("[ACI TOOL ] ->", blocked)
    allowed = aci_read_file("README.md")
    print("[ACI TOOL ] ->", {**allowed, "content": allowed.get("content", "")[:40] + "..."})
    assert blocked["ok"] is False and blocked["code"] == "ERR_BOUNDARY_VIOLATION"
    if not blocked.get("next_action"):
        print("[FAIL] ACI error has no next_action: the model knows it failed but not how to recover.")
        sys.exit(1)
    assert allowed["ok"] is True
    print("[PASS] ACI returned an actionable contract instead of a raw stack trace, and still served the legitimate read.")


if __name__ == "__main__":
    main()
