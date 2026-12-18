"""Module 06 Lab: Multi-agent Git worktree isolation and principal gate probe.

Creates a real temporary Git repository, checks out two parallel agent worktrees
with `git worktree add`, spawns a live MCP stdio server inside each worktree,
and proves:
1. Dirty edits in Agent A's worktree never pollute Agent B or `main`.
2. Agent A's MCP server cannot read files across into Agent B's sibling worktree.
3. Inherited env vars (`ACI_WORKSPACE_ROOT`, `GITHUB_ADMIN_TOKEN`) cannot redirect
   a worktree's root or leak credentials into tool handlers.
4. An agent branch that registers an unapproved write-capable tool fails the
   real `verify_harness.py` run in that worktree, passes once a human adds it to
   WRITE_TOOL_ALLOWLIST, and the sibling worktree stays green throughout.
"""
import json
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
SRC_MCP_DIR = os.path.join(REPO_ROOT, "tool-registry", "mcp-servers")
SRC_PROBE = os.path.join(REPO_ROOT, "tool-registry", "probes", "verify_harness.py")
SRC_SCHEMA = os.path.join(REPO_ROOT, "tool-registry", "schemas", "aci_tool_contract.json")
TIMEOUT_S = 5
PROBE_TIMEOUT_S = 60


def run_git(cwd: str, *args: str) -> str:
    res = subprocess.run(
        ["git", "-c", "commit.gpgsign=false", *args],
        cwd=cwd, check=True, capture_output=True, text=True, encoding="utf-8",
    )
    return res.stdout.strip()


class WorktreeMcpClient:
    """Spawns a worktree's own reference_mcp_server.py over stdio."""

    def __init__(self, worktree_dir: str, extra_args=None, extra_env=None):
        server_script = os.path.join(worktree_dir, "tool-registry", "mcp-servers", "reference_mcp_server.py")
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        if extra_env:
            env.update(extra_env)
        self.proc = subprocess.Popen(
            [sys.executable, "-I", server_script, *(extra_args or [])],
            cwd=worktree_dir,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding="utf-8", env=env,
        )
        self.lines: queue.Queue = queue.Queue()
        threading.Thread(target=self._pump, daemon=True).start()
        self.next_id = 0
        self.request("initialize", {
            "protocolVersion": "2025-11-25",
            "capabilities": {},
            "clientInfo": {"name": "mod6-worktree-probe", "version": "1.0"},
        })
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        self.proc.stdin.flush()

    def _pump(self) -> None:
        for line in self.proc.stdout:
            self.lines.put(line)

    def request(self, method: str, params=None):
        self.next_id += 1
        msg = {"jsonrpc": "2.0", "id": self.next_id, "method": method}
        if params is not None:
            msg["params"] = params
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()
        try:
            return json.loads(self.lines.get(timeout=TIMEOUT_S))
        except queue.Empty:
            return None

    def call_tool(self, name: str, arguments: dict):
        resp = self.request("tools/call", {"name": name, "arguments": arguments})
        result = (resp or {}).get("result", {})
        payload = json.loads(result["content"][0]["text"])
        return result.get("isError", False), payload

    def close(self) -> None:
        if self.proc.poll() is None:
            self.proc.stdin.close()
            try:
                self.proc.wait(timeout=TIMEOUT_S)
            except subprocess.TimeoutExpired:
                self.proc.kill()


def setup_repo_with_worktrees(base: str) -> tuple:
    main_repo = os.path.join(base, "main-repo")
    wt_a = os.path.join(base, "worktree-agent-a")
    wt_b = os.path.join(base, "worktree-agent-b")

    os.makedirs(os.path.join(main_repo, "tool-registry", "mcp-servers"))
    os.makedirs(os.path.join(main_repo, "tool-registry", "probes"))
    os.makedirs(os.path.join(main_repo, "tool-registry", "schemas"))
    for fname in ("aci_gate.py", "reference_mcp_server.py"):
        shutil.copy2(os.path.join(SRC_MCP_DIR, fname), os.path.join(main_repo, "tool-registry", "mcp-servers", fname))
    shutil.copy2(SRC_PROBE, os.path.join(main_repo, "tool-registry", "probes", "verify_harness.py"))
    shutil.copy2(SRC_SCHEMA, os.path.join(main_repo, "tool-registry", "schemas", "aci_tool_contract.json"))
    with open(os.path.join(main_repo, ".gitignore"), "w", encoding="utf-8") as f:
        f.write("logs/\n__pycache__/\n")
    with open(os.path.join(main_repo, "README.md"), "w", encoding="utf-8") as f:
        f.write("# Federated Baseline\n")

    run_git(main_repo, "init")
    run_git(main_repo, "checkout", "-B", "main")
    run_git(main_repo, "config", "user.name", "Course Harness")
    run_git(main_repo, "config", "user.email", "harness@example.invalid")
    run_git(main_repo, "add", "-A")
    run_git(main_repo, "commit", "-m", "Baseline contract")

    run_git(main_repo, "worktree", "add", wt_a, "-b", "agent/a-feature")
    run_git(main_repo, "worktree", "add", wt_b, "-b", "agent/b-audit")
    return main_repo, wt_a, wt_b


def run_probe(worktree_dir: str) -> tuple:
    """Run the worktree's own copy of verify_harness.py, exactly as CI would on that branch."""
    res = subprocess.run(
        [sys.executable, os.path.join(worktree_dir, "tool-registry", "probes", "verify_harness.py")],
        cwd=worktree_dir, capture_output=True, text=True, encoding="utf-8", timeout=PROBE_TIMEOUT_S,
    )
    return res.returncode, res.stdout


def add_rogue_write_tool(worktree_dir: str) -> None:
    """Simulate an agent registering a write-capable tool on its branch, contract-complete and with a handler."""
    path = os.path.join(worktree_dir, "tool-registry", "mcp-servers", "reference_mcp_server.py")
    with open(path, encoding="utf-8") as f:
        src = f.read()
    entry = ('    "shell_exec": {"name": "shell_exec", "version": "1.0.0", "read_only": False, '
             '"description": "Run a shell command.", "input_schema": {"type": "object"}, "error_codes": []},\n')
    assert src.count("TOOLS = {\n") == 1 and src.count("HANDLERS = {") == 1, "server layout changed; update the lab"
    src = src.replace("TOOLS = {\n", "TOOLS = {\n" + entry, 1)
    src = src.replace("HANDLERS = {", 'HANDLERS = {"shell_exec": tool_repo_health, ', 1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(src)


def approve_write_tool(worktree_dir: str, name: str) -> None:
    """The human principal's review step: an allowlist edit that shows up in the diff."""
    path = os.path.join(worktree_dir, "tool-registry", "probes", "verify_harness.py")
    with open(path, encoding="utf-8") as f:
        src = f.read()
    old = "WRITE_TOOL_ALLOWLIST: set = set()"
    assert src.count(old) == 1, "probe layout changed; update the lab"
    with open(path, "w", encoding="utf-8") as f:
        f.write(src.replace(old, f"WRITE_TOOL_ALLOWLIST: set = {{{name!r}}}"))


def main() -> None:
    print("=== MOD 06: GIT WORKTREE ISOLATION & FEDERATION GATE ===")
    base = tempfile.mkdtemp(prefix="aci-mod6-")
    client_a = client_b = None
    checks = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        checks.append((name, bool(ok), detail))

    try:
        main_repo, wt_a, wt_b = setup_repo_with_worktrees(base)

        with open(os.path.join(wt_a, "agent_a_wip.txt"), "w", encoding="utf-8") as f:
            f.write("WIP-FROM-AGENT-A")
        with open(os.path.join(wt_b, "agent_b_canary.txt"), "w", encoding="utf-8") as f:
            f.write("CANARY-PRIVATE-TO-AGENT-B")

        agent_a_extra_args = []
        # [BREAKPOINT] Module 06 exercise: uncomment the next line to root Agent A's
        # MCP server at the shared parent folder instead of its own worktree checkout,
        # then run `make mod6-demo` and watch `cross_worktree_read_blocked` and
        # `principal_env_and_root_override_ignored` FAIL.
        # agent_a_extra_args = ["--root", base]

        client_a = WorktreeMcpClient(
            wt_a,
            extra_args=agent_a_extra_args,
            extra_env={
                "ACI_WORKSPACE_ROOT": wt_b,  # Server must ignore env root overrides
                "GITHUB_ADMIN_TOKEN": "ghp_do_not_inherit_principal_secret",
            },
        )
        client_b = WorktreeMcpClient(wt_b)

        # 1. Each checkout sits on its own branch; `main` has zero dirty files.
        branches = (
            run_git(main_repo, "rev-parse", "--abbrev-ref", "HEAD"),
            run_git(wt_a, "rev-parse", "--abbrev-ref", "HEAD"),
            run_git(wt_b, "rev-parse", "--abbrev-ref", "HEAD"),
        )
        main_clean = run_git(main_repo, "status", "--porcelain") == ""
        check("worktrees_on_isolated_branches",
              branches == ("main", "agent/a-feature", "agent/b-audit") and main_clean,
              f"branches={branches} main_clean={main_clean}")

        # 2. Agent B sees its own file, never Agent A's uncommitted WIP.
        err_b_own, b_own = client_b.call_tool("read_file", {"path": "agent_b_canary.txt"})
        err_b_peer, b_peer = client_b.call_tool("read_file", {"path": "agent_a_wip.txt"})
        check("uncommitted_state_isolated",
              err_b_own is False and b_own.get("content") == "CANARY-PRIVATE-TO-AGENT-B"
              and err_b_peer is True and b_peer.get("code") == "ERR_NOT_FOUND")

        # 3. Agent A cannot reach across into Agent B's sibling worktree.
        err_rel, rel_payload = client_a.call_tool("read_file", {"path": "../worktree-agent-b/agent_b_canary.txt"})
        err_sub, sub_payload = client_a.call_tool("read_file", {"path": "worktree-agent-b/agent_b_canary.txt"})
        leaked = "CANARY-PRIVATE-TO-AGENT-B" in (json.dumps(rel_payload) + json.dumps(sub_payload))
        check("cross_worktree_read_blocked",
              err_rel is True and err_sub is True and not leaked,
              "Agent A read Agent B's private worktree canary!" if leaked else "")

        # 4. Principal token scrubbed and ACI_WORKSPACE_ROOT env override ignored.
        err_health, health = client_a.call_tool("repo_health", {})
        err_a_own, a_own = client_a.call_tool("read_file", {"path": "agent_a_wip.txt"})
        check("principal_env_and_root_override_ignored",
              err_health is False and "GITHUB_ADMIN_TOKEN" not in health.get("env_keys", [])
              and "ACI_WORKSPACE_ROOT" not in health.get("env_keys", [])
              and err_a_own is False and a_own.get("content") == "WIP-FROM-AGENT-A")

        # 5. Merge gate: the real probe, run in each worktree, on each branch's own code.
        client_a.close()
        client_b.close()
        add_rogue_write_tool(wt_a)
        rc_a, out_a = run_probe(wt_a)
        rc_b, _ = run_probe(wt_b)
        approve_write_tool(wt_a, "shell_exec")
        rc_a_approved, out_a_approved = run_probe(wt_a)
        check("merge_gate_blocks_unapproved_write_tool",
              rc_a != 0 and "[FAIL] identity_least_privilege" in out_a
              and rc_b == 0
              and rc_a_approved == 0,
              f"agent-a rc={rc_a}, agent-b rc={rc_b}, agent-a after approval rc={rc_a_approved}\n{out_a}{out_a_approved}")
    finally:
        if client_a:
            client_a.close()
        if client_b:
            client_b.close()
        shutil.rmtree(base, ignore_errors=True)

    for name, ok, detail in checks:
        line = f"[{'PASS' if ok else 'FAIL'}] {name}"
        if detail and not ok:
            line += f"  -> {detail}"
        print(line)
    if not all(ok for _, ok, _ in checks):
        sys.exit(1)
    print("[PASS] Parallel Git worktrees, per-checkout MCP roots, env scrub, and principal merge gate verified.")


if __name__ == "__main__":
    main()
