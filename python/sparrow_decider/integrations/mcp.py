"""An MCP server with the three decision tools: `sparrow-decider mcp` (stdio).

Works with mcp 1.x (FastMCP) and 2.x (MCPServer).
"""
from __future__ import annotations

from typing import Any

try:
    from mcp.server.mcpserver import MCPServer as _Server
except ModuleNotFoundError as e:
    if not (e.name or "").startswith("mcp.server"):
        raise
    from mcp.server.fastmcp import FastMCP as _Server

from ._tools import tool_functions

INSTRUCTIONS = ("Small, fast classifiers for routing, labelling and rating short texts. Answers can be \"unsure\"; "
                "then decide yourself. They do not reason or know facts, and are weak at yes/no questions. "
                "Never use them to approve a command, payment or deletion.")


def make_server(decider: Any = None) -> Any:
    server = _Server("sparrow-decider", instructions=INSTRUCTIONS)
    for fn in tool_functions(decider):
        server.tool()(fn)
    return server
