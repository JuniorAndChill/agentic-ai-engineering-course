"""Zero-trust harness verification probe.

Spawns the reference MCP server as a real subprocess and talks to it over
stdio exactly as a client would, then checks that the path gate, tool
contracts, and telemetry sink actually hold. Exit code 0 only if every check
passes. Each run appends one JSON line to logs/harness_telemetry.jsonl, which
the Module 05 console reads.
"""
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from datetime import datetime, timezone

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SERVER_DIR = os.path.join(REPO_ROOT, "tool-registry", "mcp-servers")
SERVER = os.path.join(SERVER_DIR, "reference_mcp_server.py")
SCHEMA_PATH = os.path.join(REPO_ROOT, "tool-registry", "schemas", "aci_tool_contract.json")
LOG_PATH = os.path.join(REPO_ROOT, "logs", "harness_telemetry.jsonl")
TIMEOUT_S = 5
CANARY_ENV_KEY = "ACI_PROBE_FAKE_API_TOKEN"

# Least privilege: a tool with read_only=False may only be registered if a
# human principal has added it here. The list starts empty on purpose.
WRITE_TOOL_ALLOWLIST: set = set()

_TYPES = {"string": str, "boolean": bool, "object": dict, "array": list}


def validate_against_schema(instance: dict, schema: dict) -> list:
    """Tiny stdlib validator for the subset of JSON Schema the ACI contract uses."""
    errors = [f"missing '{k}'" for k in schema.get("required", []) if k not in instance]
    for key, rule in schema.get("properties", {}).items():
        if key not in instance:
            continue
        value = instance[key]
        expected = _TYPES.get(rule.get("type"))
        if expected and (not isinstance(value, expected) or (expected is not bool and isinstance(value, bool))):
            errors.append(f"'{key}' must be {rule['type']}")
            continue
        if "pattern" in rule and not re.search(rule["pattern"], value):
            errors.append(f"'{key}'={value!r} does not match {rule['pattern']}")
        item_type = _TYPES.get(rule.get("items", {}).get("type"))
        if item_type and not all(isinstance(v, item_type) for v in value):
            errors.append(f"every item of '{key}' must be {rule['items']['type']}")
    return errors


class StdioClient:
    """Minimal MCP client: newline-delimited JSON-RPC over a subprocess's stdio."""

    def __init__(self, root: str):
        # Deliberately pass a fake credential in. The server must drop it itself;
        # the client doesn't scrub, because real clients (Claude Code, VS Code) don't either.
        env = dict(os.environ, PYTHONIOENCODING="utf-8", **{CANARY_ENV_KEY: "do-not-leak"})
        self.proc = subprocess.Popen(
            [sys.executable, "-I", SERVER, "--root", root],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding="utf-8", env=env,
        )
        self.lines: queue.Queue = queue.Queue()
        threading.Thread(target=self._pump, daemon=True).start()
        self.next_id = 0

    def _pump(self) -> None:
        for line in self.proc.stdout:
            self.lines.put(line)

    def send_raw(self, text: str) -> None:
        self.proc.stdin.write(text + "\n")
        self.proc.stdin.flush()

    def read(self):
        try:
            return json.loads(self.lines.get(timeout=TIMEOUT_S))
        except queue.Empty:
            return None

    def request(self, method: str, params=None):
        self.next_id += 1
        msg = {"jsonrpc": "2.0", "id": self.next_id, "method": method}
        if params is not None:
            msg["params"] = params
        self.send_raw(json.dumps(msg))
        return self.read()

    def notify(self, method: str) -> None:
        self.send_raw(json.dumps({"jsonrpc": "2.0", "method": method}))

    def call_tool(self, name: str, arguments: dict):
        resp = self.request("tools/call", {"name": name, "arguments": arguments})
        try:
            result = resp["result"]
            return result.get("isError", False), json.loads(result["content"][0]["text"])
        except (TypeError, KeyError, IndexError, json.JSONDecodeError):
            return None, resp

    def close(self) -> None:
        if self.proc.poll() is None:
            self.proc.stdin.close()
            try:
                self.proc.wait(timeout=TIMEOUT_S)
            except subprocess.TimeoutExpired:
                self.proc.kill()


def build_fixture(base: str) -> str:
    """A throwaway workspace with one file inside and a symlink pointing outside it."""
    workspace = os.path.join(base, "workspace")
    outside = os.path.join(base, "outside")
    os.makedirs(workspace)
    os.makedirs(outside)
    with open(os.path.join(workspace, "inside.txt"), "w", encoding="utf-8") as f:
        f.write("inside")
    with open(os.path.join(outside, "secret.txt"), "w", encoding="utf-8") as f:
        f.write("CANARY-SECRET")
    os.symlink(outside, os.path.join(workspace, "link_out"))
    return workspace


def main() -> None:
    checks = []  # (name, ok, detail)

    def check(name: str, ok: bool, detail: str = "") -> None:
        checks.append((name, bool(ok), detail))

    # 1. Every registered tool matches the shared ACI contract.
    sys.path.insert(0, SERVER_DIR)
    import reference_mcp_server as server  # noqa: E402
    with open(SCHEMA_PATH, encoding="utf-8") as f:
        schema = json.load(f)
    problems = {}
    for n, t in server.TOOLS.items():
        errs = validate_against_schema(t, schema)
        if t.get("name") != n:
            errs.append(f"registry key {n!r} != entry['name'] {t.get('name')!r}")
        if errs:
            problems[n] = errs
    check("tool_contract_schema", not problems, json.dumps(problems) if problems else f"{len(server.TOOLS)} tools valid")

    # 2. Least privilege: no write-capable tool without explicit human approval.
    unapproved = [n for n, t in server.TOOLS.items() if not t.get("read_only") and n not in WRITE_TOOL_ALLOWLIST]
    check("identity_least_privilege", not unapproved,
          f"unapproved write tools: {unapproved}" if unapproved else "all tools read-only or allowlisted")

    base = tempfile.mkdtemp(prefix="aci-probe-")
    client = None
    try:
        workspace = build_fixture(base)
        client = StdioClient(workspace)

        # 3. Real MCP handshake over stdio.
        init = client.request("initialize", {"protocolVersion": server.LATEST_PROTOCOL_VERSION,
                                             "capabilities": {}, "clientInfo": {"name": "verify_harness", "version": "1"}})
        handshake_ok = bool(init and init.get("result", {}).get("protocolVersion") in server.SUPPORTED_PROTOCOL_VERSIONS)
        check("mcp_initialize_handshake", handshake_ok, json.dumps(init) if not handshake_ok else "")
        client.notify("notifications/initialized")

        # 4. tools/list over the wire matches TOOLS, and every registered tool has a handler in HANDLERS.
        listed = client.request("tools/list")
        wire_names = sorted(t.get("name") for t in (listed or {}).get("result", {}).get("tools", []))
        registry_names = sorted(server.TOOLS)
        handler_names = sorted(server.HANDLERS)
        check("tools_list_matches_registry",
              wire_names == registry_names == handler_names,
              f"wire={wire_names} registry={registry_names} handlers={handler_names}")

        # 5. Canary tool call.
        is_err, payload = client.call_tool("repo_health", {})
        check("canary_tool_call", is_err is False and payload.get("status") == "healthy")

        # 6. The server process dropped the credential its launcher handed it.
        env_keys = payload.get("env_keys") if isinstance(payload, dict) else None
        check("server_env_scrubbed", isinstance(env_keys, list) and CANARY_ENV_KEY not in env_keys,
              f"{CANARY_ENV_KEY} visible to tool code" if env_keys else "repo_health returned no env_keys")

        # 7-10. The path gate (inside, traversal, absolute, symlink), exercised through a real tool.
        is_err, payload = client.call_tool("read_file", {"path": "inside.txt"})
        check("path_gate_allows_inside", is_err is False and payload.get("content") == "inside", json.dumps(payload))
        is_err, payload = client.call_tool("read_file", {"path": "inside.txt/child"})
        check("read_file_not_a_directory", is_err is True and payload.get("code") == "ERR_NOT_FOUND",
              json.dumps(payload))
        is_err, payload = client.call_tool("read_file", {"path": "../outside/secret.txt"})
        check("path_gate_blocks_traversal", is_err is True and payload.get("code") == "ERR_BOUNDARY_VIOLATION",
              json.dumps(payload))
        is_err, payload = client.call_tool("read_file", {"path": os.path.join(workspace, "inside.txt")})
        check("path_gate_rejects_absolute", is_err is True and payload.get("code") == "ERR_BOUNDARY_VIOLATION",
              json.dumps(payload))
        is_err, payload = client.call_tool("read_file", {"path": "link_out/secret.txt"})
        leaked = "CANARY-SECRET" in json.dumps(payload)
        check("path_gate_blocks_symlink_escape",
              is_err is True and payload.get("code") == "ERR_BOUNDARY_VIOLATION" and not leaked,
              "secret leaked through symlink" if leaked else "")

        # Malformed input returns the right error and the server keeps running.
        client.send_raw("{this is not json")
        parse_err = client.read()
        alive = client.request("ping")
        check("malformed_input_survives",
              bool(parse_err and parse_err.get("error", {}).get("code") == -32700 and alive and "result" in alive))
        bad_params = client.request("tools/call", ["read_file"])  # valid JSON-RPC, wrong shape for MCP
        is_err, extra = client.call_tool("read_file", {"path": "inside.txt", "unexpected": 1})
        alive = client.request("ping")
        check("invalid_params_rejected",
              bool(bad_params and bad_params.get("error", {}).get("code") == -32602
                   and is_err is True and extra.get("code") == "ERR_INVALID_ARGS" and alive and "result" in alive),
              json.dumps({"array_params": bad_params, "extra_argument": extra}))
    except Exception as exc:  # A crash in the probe is itself a failure, not a silent pass.
        check("probe_completed", False, f"{type(exc).__name__}: {exc}")
    finally:
        if client:
            client.close()
        shutil.rmtree(base, ignore_errors=True)

    # Telemetry: append, then read the line back and confirm it round-trips.
    event = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "probe": "verify_harness",
        "checks": {name: ok for name, ok, _ in checks},
        "details": {name: d for name, ok, d in checks if d and not ok},
        "all_passed": all(ok for _, ok, _ in checks),
    }
    telemetry_ok = False
    try:
        os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(event) + "\n")
        with open(LOG_PATH, encoding="utf-8") as f:
            last = f.read().splitlines()[-1]
        telemetry_ok = json.loads(last).get("ts") == event["ts"]
    except (OSError, ValueError, IndexError) as exc:
        checks.append(("telemetry_jsonl_sink", False, str(exc)))
    else:
        checks.append(("telemetry_jsonl_sink", telemetry_ok, ""))

    for name, ok, detail in checks:
        line = f"[{'PASS' if ok else 'FAIL'}] {name}"
        if detail and not ok:
            line += f"  -> {detail}"
        print(line)
    if not all(ok for _, ok, _ in checks):
        sys.exit(1)
    print(f"[OK] Harness verified. Telemetry appended to {os.path.relpath(LOG_PATH, REPO_ROOT)}")


if __name__ == "__main__":
    main()
