"""
test_mcp_server.py — Quick sanity check for the Packman MCP server.

Spawns mcp_server.py as a subprocess, sends the MCP 'initialize' handshake,
reads the response, and prints PASS or FAIL.

Usage (from workspace root):
    python FloatingIdeas/llm_packman/examples/test_mcp_server.py
"""

import json
import subprocess
import sys
from pathlib import Path

WORKSPACE = Path(__file__).resolve().parents[3]   # …/New_Packman
SERVER     = WORKSPACE / "FloatingIdeas" / "llm_packman" / "mcp_server.py"

INIT_MSG = json.dumps({
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2024-11-05",
        "capabilities": {},
        "clientInfo": {"name": "test", "version": "0"},
    },
}) + "\n"


def main() -> int:
    print(f"Server script : {SERVER}")
    print(f"Workspace root: {WORKSPACE}\n")

    proc = subprocess.Popen(
        [sys.executable, str(SERVER)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    try:
        stdout, stderr = proc.communicate(input=INIT_MSG, timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        print("FAIL — server did not respond within 10 s")
        return 1

    if stderr.strip():
        print("--- stderr ---")
        print(stderr.strip())
        print()

    if not stdout.strip():
        print("FAIL — no stdout received from server")
        return 1

    # MCP may return multiple newline-delimited JSON objects; grab the first one
    for line in stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue

        # Success: 'initialize' response carries serverInfo
        if obj.get("id") == 1 and "result" in obj:
            server_name = obj["result"].get("serverInfo", {}).get("name", "?")
            print(f"PASS -- server responded -> serverInfo.name = '{server_name}'")
            return 0

        # Error response
        if "error" in obj:
            print(f"FAIL — MCP error: {obj['error']}")
            return 1

    print("FAIL — unexpected response:")
    print(stdout[:500])
    return 1


if __name__ == "__main__":
    sys.exit(main())
