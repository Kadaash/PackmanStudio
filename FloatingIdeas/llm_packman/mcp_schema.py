"""
mcp_schema.py — Convert TOOL_SCHEMAS (OpenAI format) → MCP Tool definitions.

Isolated in its own module so that `from mcp.types import Tool` is the ONLY
place mcp is imported. If mcp is not installed, tool_registry.py and cli.py
continue to work completely unchanged.

Usage:
    from llm_packman.mcp_schema import openai_schemas_to_mcp
    tools = openai_schemas_to_mcp()   # -> list[mcp.types.Tool]
"""

from __future__ import annotations

try:
    from mcp.types import Tool
    _MCP_AVAILABLE = True
except ImportError:
    _MCP_AVAILABLE = False
    Tool = None  # type: ignore[assignment,misc]


def openai_schemas_to_mcp() -> list:
    """Convert TOOL_SCHEMAS from OpenAI function-calling format to MCP Tool objects.

    OpenAI format:
        {
            "type": "function",
            "function": {
                "name": "...",
                "description": "...",
                "parameters": { <JSON Schema> }
            }
        }

    MCP Tool format (mcp.types.Tool):
        Tool(
            name        = "...",
            description = "...",
            inputSchema = { <JSON Schema> }   # identical structure
        )

    The JSON Schema under "parameters" / "inputSchema" is the same in both
    protocols, so no transformation of the schema body is needed.
    """
    if not _MCP_AVAILABLE:
        raise ImportError(
            "The 'mcp' package is not installed.\n"
            "Install it with:  pip install mcp\n"
            "Then restart the MCP server."
        )

    # Import here (not at module top) to keep the import guard meaningful
    from mcp.types import Tool  # noqa: F811 (re-import inside guard)
    from .tool_registry import TOOL_SCHEMAS

    result: list[Tool] = []
    for schema_entry in TOOL_SCHEMAS:
        fn = schema_entry["function"]
        result.append(
            Tool(
                name        =fn["name"],
                description =fn["description"],
                inputSchema =fn["parameters"],
            )
        )
    return result
