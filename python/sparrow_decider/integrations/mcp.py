"""An MCP server with the three decision tools: `sparrow-decider mcp` (stdio).

Works with mcp 1.x (FastMCP) and 2.x (MCPServer).
"""
from __future__ import annotations

import functools
from typing import Any

try:
    from mcp.server.mcpserver import MCPServer as _Server
    from mcp.server.mcpserver.exceptions import ToolError
except ModuleNotFoundError as e:
    if not (e.name or "").startswith("mcp.server"):
        raise
    from mcp.server.fastmcp import FastMCP as _Server
    from mcp.server.fastmcp.exceptions import ToolError

from ..client import SparrowError
from ._tools import tool_functions

INSTRUCTIONS = ("Small, fast classifiers for routing, labelling and rating short texts. Answers can be \"unsure\"; "
                "then decide yourself. They do not reason or know facts, and are weak at yes/no questions. "
                "Never use them to approve a command, payment or deletion.")


def _with_reason(fn):
    """The same tool, with a refused request or an unreachable server reported as a ToolError. The caller then
    gets is_error with the reason in the text. mcp 2 gives any other exception as "Error executing tool NAME"
    alone and keeps the reason in the server's own log, where an agent never sees it."""
    @functools.wraps(fn)
    def tool(*args: Any, **kwargs: Any) -> Any:
        try:
            return fn(*args, **kwargs)
        except (ValueError, SparrowError) as e:
            raise ToolError(str(e) or type(e).__name__) from None
    return tool


def make_server(decider: Any = None) -> Any:
    server = _Server("sparrow-decider", instructions=INSTRUCTIONS)
    for fn in tool_functions(decider):
        server.tool()(_with_reason(fn))
    return server
