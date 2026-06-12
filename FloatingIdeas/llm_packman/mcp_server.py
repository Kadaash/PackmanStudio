"""
mcp_server.py — Packman MCP Server (stdio transport)

Exposes all 28 packman tools via the Model Context Protocol so that any
MCP-aware LLM host (Claude Desktop, VS Code Copilot, Cursor …) can call
them natively without the user running a CLI command and copying JSON.

== Quick start ==

    pip install mcp
    python FloatingIdeas/llm_packman/mcp_server.py

== Host configuration ==

See FloatingIdeas/llm_packman/examples/mcp_config.json for ready-to-paste
configuration snippets for Claude Desktop and VS Code.

== Fallback ==

If the mcp package is not available, or if your organisation's MCP policy
blocks this server, continue using the CLI bridge instead:

    python FloatingIdeas/llm_packman/cli.py <tool_name> '<json_args>'

== Architecture ==

    LLM host
      │  MCP JSON-RPC (stdio)
      ▼
    mcp_server.py          ← this file (thin adapter, ~80 lines of logic)
      │  list_tools()      → mcp_schema.openai_schemas_to_mcp()
      │  call_tool(name)   → tool_registry.dispatch(ws, name, args)
      ▼
    tool_registry.py       ← UNCHANGED: shared core with cli.py
      ▼
    tools/*.py             ← UNCHANGED: all tool implementations
      ▼
    packmanlib / packmancli ← UNCHANGED: domain library
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path


# ──────────────────────────────────────────────────────────────────────────────
# Guard: print a clear error if mcp is not installed instead of a traceback
# ──────────────────────────────────────────────────────────────────────────────

try:
    import mcp.server.stdio
    from mcp.server import Server
    from mcp.types import TextContent, Tool
except ImportError:
    print(
        "ERROR: The 'mcp' package is not installed.\n"
        "\n"
        "  Install it:  pip install mcp\n"
        "\n"
        "Alternatively, use the CLI bridge fallback:\n"
        "  python FloatingIdeas/llm_packman/cli.py <tool_name> '<json_args>'\n",
        file=sys.stderr,
    )
    sys.exit(1)


# ──────────────────────────────────────────────────────────────────────────────
# Bootstrap: make llm_packman importable regardless of cwd
# ──────────────────────────────────────────────────────────────────────────────

def _setup_paths() -> str:
    """Add FloatingIdeas/ to sys.path and return the workspace root."""
    here = Path(__file__).resolve()
    # mcp_server.py  →  llm_packman/  →  FloatingIdeas/  →  workspace root
    floating_ideas = here.parent.parent
    workspace_root = floating_ideas.parent

    floating_str = str(floating_ideas)
    if floating_str not in sys.path:
        sys.path.insert(0, floating_str)

    return str(workspace_root)


WORKSPACE_ROOT = _setup_paths()


# ──────────────────────────────────────────────────────────────────────────────
# Import llm_packman modules (after path is set up)
# ──────────────────────────────────────────────────────────────────────────────

from llm_packman.workspace import WorkspaceState        # noqa: E402
from llm_packman.tool_registry import dispatch          # noqa: E402
from llm_packman.mcp_schema import openai_schemas_to_mcp  # noqa: E402


# ──────────────────────────────────────────────────────────────────────────────
# Workspace state — one instance for the full server lifetime
# ──────────────────────────────────────────────────────────────────────────────

ws = WorkspaceState(WORKSPACE_ROOT)
ws.load_or_refresh()


# ──────────────────────────────────────────────────────────────────────────────
# MCP server
# ──────────────────────────────────────────────────────────────────────────────

app = Server("packman-mcp")


@app.list_tools()
async def list_tools() -> list[Tool]:
    """Return all 28 packman tools as MCP Tool definitions.

    Tool schemas are auto-derived from TOOL_SCHEMAS in tool_registry.py —
    the same source used by the CLI bridge, so they are always in sync.
    """
    return openai_schemas_to_mcp()


@app.call_tool()
async def call_tool(name: str, arguments: dict | None) -> list[TextContent]:
    """Dispatch an MCP tool call to the packman tool registry.

    Any result dict with "ok": false is returned as normal MCP content
    (not an MCP protocol error) so the LLM can see the error message and
    decide how to recover — consistent with the CLI bridge behaviour.
    """
    args = arguments or {}
    result = dispatch(ws, name, args)
    return [
        TextContent(
            type="text",
            text=json.dumps(result, indent=2, default=str),
        )
    ]


# ──────────────────────────────────────────────────────────────────────────────
# Entry point
# ──────────────────────────────────────────────────────────────────────────────

async def _run() -> None:
    async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
        await app.run(
            read_stream,
            write_stream,
            app.create_initialization_options(),
        )


if __name__ == "__main__":
    asyncio.run(_run())
