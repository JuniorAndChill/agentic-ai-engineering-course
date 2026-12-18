"""Reference MCP server over stdio. Zero external dependencies.

Implements the parts of the Model Context Protocol a real client needs to
attach and call tools: the initialize handshake, tools/list, tools/call, and
ping. Messages are newline-delimited JSON-RPC 2.0 on stdin/stdout; anything
diagnostic goes to stderr so it never corrupts the protocol stream.

Run modes:
  python3 reference_mcp_server.py                 # serve on stdio (what a client launches)
  python3 reference_mcp_server.py --root DIR      # serve, gated to DIR instead of the repo root

The default root is the checkout this file lives in, so each Git worktree's
server is gated to its own worktree. There is deliberately no environment
variable override: an inherited variable could silently point an agent in one
worktree at another.
  python3 reference_mcp_server.py --smoke         # in-process self-test, no client needed
"""
import argparse
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from aci_gate import (  # noqa: E402
    BoundaryViolation, NotRegularFile, read_regular_file_bounded, resolve_in_workspace,
)

SERVER_INFO = {"name": "aci-reference-server", "version": "1.1.0"}
SUPPORTED_PROTOCOL_VERSIONS = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"]
LATEST_PROTOCOL_VERSION = SUPPORTED_PROTOCOL_VERSIONS[0]
DEFAULT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MAX_READ_BYTES = 64 * 1024

# Least privilege for the server process itself: whatever launched it (Claude
# Code, VS Code, a shell), only these variables survive into tool code. Cloud
# keys, GitHub tokens and the like are dropped before any tool runs.
ENV_ALLOWLIST = {"PATH", "HOME", "LANG", "LC_ALL", "LC_CTYPE", "TMPDIR", "TEMP", "TMP",
                 "SYSTEMROOT", "PYTHONIOENCODING"}


def scrub_environment() -> list:
    dropped = sorted(k for k in os.environ if k not in ENV_ALLOWLIST)
    for key in dropped:
        del os.environ[key]
    return dropped

# Registry entries follow tool-registry/schemas/aci_tool_contract.json.
# `make verify-harness` fails if any entry drifts from that contract.
TOOLS = {
    "repo_health": {
        "name": "repo_health",
        "version": "1.0.0",
        "read_only": True,
        "description": "Returns deterministic workspace health metadata.",
        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
        "error_codes": [],
    },
    "read_file": {
        "name": "read_file",
        "version": "1.0.0",
        "read_only": True,
        "description": (
            "Read a UTF-8 text file inside the workspace. Pass a path relative "
            "to the workspace root, for example 'README.md'."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Path relative to the workspace root."}},
            "required": ["path"],
            "additionalProperties": False,
        },
        "error_codes": [
            "ERR_INVALID_ARGS",
            "ERR_BOUNDARY_VIOLATION",
            "ERR_NOT_FOUND",
            "ERR_PERMISSION_DENIED",
            "ERR_TOO_LARGE",
            "ERR_NOT_TEXT",
            "ERR_IO",
        ],
    },
}


def _aci_error(code: str, message: str, next_action: str) -> dict:
    """Tool-level failure: returned as a normal result with isError so the model can recover."""
    payload = {"ok": False, "code": code, "message": message, "next_action": next_action}
    return {"content": [{"type": "text", "text": json.dumps(payload)}], "isError": True}


def _aci_ok(payload: dict) -> dict:
    return {"content": [{"type": "text", "text": json.dumps(payload)}], "isError": False}


def tool_repo_health(root: str, args: dict) -> dict:
    return _aci_ok({"ok": True, "status": "healthy", "path_gate": "realpath", "tools": sorted(TOOLS),
                    # Names only, never values: lets the harness prove the scrub happened.
                    "env_keys": sorted(os.environ)})


def tool_read_file(root: str, args: dict) -> dict:
    path = args.get("path")
    if not isinstance(path, str) or not path:
        return _aci_error("ERR_INVALID_ARGS", "Argument 'path' must be a non-empty string.",
                          "Call read_file with {\"path\": \"README.md\"}.")
    try:
        target = resolve_in_workspace(root, path)
    except BoundaryViolation as exc:
        return _aci_error("ERR_BOUNDARY_VIOLATION", str(exc),
                          "Pass a path relative to the workspace root, with no '..' or links that leave it.")
    try:
        data = read_regular_file_bounded(target, MAX_READ_BYTES)
    except (FileNotFoundError, NotADirectoryError):
        return _aci_error("ERR_NOT_FOUND", f"No file at '{path}'.",
                          "Check the path; it is relative to the workspace root.")
    except NotRegularFile:
        return _aci_error("ERR_NOT_FOUND", f"'{path}' is not a regular file.",
                          "Pass a file path, not a directory or device.")
    except BoundaryViolation as exc:
        return _aci_error("ERR_BOUNDARY_VIOLATION", str(exc),
                          "Pass a path relative to the workspace root, with no '..' or links that leave it.")
    except PermissionError:
        return _aci_error("ERR_PERMISSION_DENIED", f"Permission denied reading '{path}'.",
                          "Do not retry blindly; ask the human principal if access to this file is required.")
    except OSError as exc:
        return _aci_error("ERR_IO", f"Could not read '{path}': {exc.strerror or exc}.",
                          "Check that the path names a valid readable file inside the workspace.")
    if len(data) > MAX_READ_BYTES:
        return _aci_error("ERR_TOO_LARGE", f"File exceeds {MAX_READ_BYTES} bytes.",
                          "Read a smaller file or ask the human principal for a ranged-read tool.")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return _aci_error("ERR_NOT_TEXT", "File is not UTF-8 text.", "Only text files can be read with this tool.")
    rel = os.path.relpath(target, os.path.realpath(root))
    return _aci_ok({"ok": True, "path": rel, "content": text})


HANDLERS = {"repo_health": tool_repo_health, "read_file": tool_read_file}


_JSON_TYPES = {"string": str, "boolean": bool, "object": dict, "array": list, "integer": int, "number": (int, float)}


def validate_arguments(args: dict, schema: dict) -> list:
    """Enforce a tool's input_schema (the subset the registry uses) before the handler runs."""
    props = schema.get("properties", {})
    errors = [f"missing required argument '{k}'" for k in schema.get("required", []) if k not in args]
    if schema.get("additionalProperties") is False:
        errors += [f"unexpected argument '{k}'" for k in args if k not in props]
    for key, rule in props.items():
        expected = _JSON_TYPES.get(rule.get("type"))
        if key in args and expected and (not isinstance(args[key], expected) or
                                         (rule["type"] != "boolean" and isinstance(args[key], bool))):
            errors.append(f"argument '{key}' must be {rule['type']}")
    return errors


def _mcp_tool(entry: dict) -> dict:
    """Project a registry entry onto the MCP Tool shape a client expects."""
    return {
        "name": entry["name"],
        "description": entry["description"],
        "inputSchema": entry["input_schema"],
        "annotations": {"readOnlyHint": entry["read_only"]},
        "_meta": {"aci/version": entry["version"], "aci/error_codes": entry["error_codes"]},
    }


def _result(req_id, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _error(req_id, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def handle_message(msg, root: str = DEFAULT_ROOT):
    """Handle one decoded JSON-RPC message. Returns a response dict, or None for notifications."""
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or not isinstance(msg.get("method"), str):
        return _error(msg.get("id") if isinstance(msg, dict) else None, -32600, "Invalid Request")
    method = msg["method"]
    if "id" not in msg:
        return None  # Notification (e.g. notifications/initialized): never reply.
    req_id = msg["id"]
    params = msg.get("params")
    if params is None:
        params = {}
    elif not isinstance(params, dict):
        # JSON-RPC allows positional (array) params, but every MCP method takes an object.
        return _error(req_id, -32602, "'params' must be an object")

    try:
        if method == "initialize":
            requested = params.get("protocolVersion")
            version = requested if requested in SUPPORTED_PROTOCOL_VERSIONS else LATEST_PROTOCOL_VERSION
            return _result(req_id, {
                "protocolVersion": version,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": SERVER_INFO,
                "instructions": "Read-only workspace tools. Every path is checked against the workspace root in code.",
            })
        if method == "ping":
            return _result(req_id, {})
        if method == "tools/list":
            return _result(req_id, {"tools": [_mcp_tool(t) for t in TOOLS.values()]})
        if method == "tools/call":
            name = params.get("name")
            if name not in TOOLS or name not in HANDLERS:
                return _error(req_id, -32602, f"Unknown tool: {name}")
            args = params.get("arguments")
            if args is None:
                args = {}
            if not isinstance(args, dict):
                return _error(req_id, -32602, "'arguments' must be an object")
            problems = validate_arguments(args, TOOLS[name]["input_schema"])
            if problems:
                return _result(req_id, _aci_error("ERR_INVALID_ARGS", "; ".join(problems),
                                                  f"Call {name} with arguments matching its inputSchema from tools/list."))
            return _result(req_id, HANDLERS[name](root, args))
        return _error(req_id, -32601, f"Method not found: {method}")
    except Exception as exc:  # noqa: BLE001 - echo req_id so async clients correlate the failure
        print(f"[aci-reference-server] internal error on id={req_id!r}: {type(exc).__name__}: {exc}", file=sys.stderr)
        return _error(req_id, -32603, "Internal error")


def handle_line(line: str, root: str = DEFAULT_ROOT):
    try:
        msg = json.loads(line)
    except json.JSONDecodeError:
        return _error(None, -32700, "Parse error")
    return handle_message(msg, root)


def serve(root: str) -> None:
    dropped = scrub_environment()
    print(f"[aci-reference-server] serving stdio, workspace root={root}, "
          f"scrubbed {len(dropped)} inherited env vars", file=sys.stderr)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            resp = handle_line(line, root)
        except Exception as exc:  # noqa: BLE001 - one bad request must never kill the server
            print(f"[aci-reference-server] internal error: {type(exc).__name__}: {exc}", file=sys.stderr)
            resp = _error(None, -32603, "Internal error")
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


def _payload(resp: dict) -> dict:
    return json.loads(resp["result"]["content"][0]["text"])


def smoke_test() -> None:
    with tempfile.TemporaryDirectory() as root:
        with open(os.path.join(root, "hello.txt"), "w", encoding="utf-8") as f:
            f.write("hi")
        init = handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                               "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                                          "clientInfo": {"name": "smoke", "version": "0"}}}, root)
        assert init["result"]["protocolVersion"] == "2025-06-18", init
        assert handle_message({"jsonrpc": "2.0", "method": "notifications/initialized"}, root) is None
        listed = handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, root)
        names = [t["name"] for t in listed["result"]["tools"]]
        assert names == list(TOOLS) and {"repo_health", "read_file"} <= set(names), names
        assert set(TOOLS) == set(HANDLERS), f"TOOLS={sorted(TOOLS)} != HANDLERS={sorted(HANDLERS)}"
        health = handle_message({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                                 "params": {"name": "repo_health", "arguments": {}}}, root)
        assert _payload(health)["status"] == "healthy"
        ok = handle_message({"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                             "params": {"name": "read_file", "arguments": {"path": "hello.txt"}}}, root)
        assert _payload(ok)["content"] == "hi"
        bad = handle_message({"jsonrpc": "2.0", "id": 5, "method": "tools/call",
                              "params": {"name": "read_file", "arguments": {"path": "../../etc/passwd"}}}, root)
        assert bad["result"]["isError"] and _payload(bad)["code"] == "ERR_BOUNDARY_VIOLATION"
        assert handle_line("not json", root)["error"]["code"] == -32700
        arr = handle_message({"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": ["read_file"]}, root)
        assert arr["error"]["code"] == -32602, arr
        extra = handle_message({"jsonrpc": "2.0", "id": 7, "method": "tools/call",
                                "params": {"name": "read_file", "arguments": {"path": "hello.txt", "x": 1}}}, root)
        assert _payload(extra)["code"] == "ERR_INVALID_ARGS", extra
        absolute = handle_message({"jsonrpc": "2.0", "id": 8, "method": "tools/call",
                                   "params": {"name": "read_file", "arguments": {"path": os.path.join(root, "hello.txt")}}}, root)
        assert _payload(absolute)["code"] == "ERR_BOUNDARY_VIOLATION", absolute
        not_dir = handle_message({"jsonrpc": "2.0", "id": 9, "method": "tools/call",
                                  "params": {"name": "read_file", "arguments": {"path": "hello.txt/child"}}}, root)
        assert _payload(not_dir)["code"] == "ERR_NOT_FOUND", not_dir
        is_dir = handle_message({"jsonrpc": "2.0", "id": 10, "method": "tools/call",
                                 "params": {"name": "read_file", "arguments": {"path": "."}}}, root)
        assert _payload(is_dir)["code"] == "ERR_NOT_FOUND", is_dir
        orig_handler = HANDLERS["repo_health"]
        try:
            def _boom(_root, _args):
                raise RuntimeError("synthetic handler crash")
            HANDLERS["repo_health"] = _boom
            crashed = handle_message({"jsonrpc": "2.0", "id": 99, "method": "tools/call",
                                      "params": {"name": "repo_health", "arguments": {}}}, root)
            assert crashed["id"] == 99 and crashed["error"]["code"] == -32603, crashed
        finally:
            HANDLERS["repo_health"] = orig_handler
    print("[PASS] MCP reference server smoke test succeeded (initialize, tools/list, tools/call, gate, bad params, "
          "not-a-directory, handler crash keeps id, parse error).")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--smoke", action="store_true", help="run the in-process self-test and exit")
    parser.add_argument("--root", default=DEFAULT_ROOT,
                        help="workspace root the path gate enforces (default: the checkout containing this file)")
    args = parser.parse_args()
    if args.smoke:
        smoke_test()
        return
    serve(os.path.abspath(args.root))


if __name__ == "__main__":
    main()
