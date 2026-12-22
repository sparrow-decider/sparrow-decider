"""Start `sparrow-decider mcp` and call a tool over stdio, as an MCP host would.

    pip install "sparrow-decider[mcp]" && python examples/mcp_client.py

To add it to a host, use this in its MCP settings:
    {"mcpServers": {"sparrow": {"command": "sparrow-decider", "args": ["mcp"]}}}
"""
import asyncio
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SERVER = StdioServerParameters(command=sys.executable, args=["-m", "sparrow_decider.cli", "mcp"])


async def main():
    async with stdio_client(SERVER) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        print("tools:", [t.name for t in (await session.list_tools()).tools])
        result = await session.call_tool("sparrow_choose", {
            "text": "I was charged twice, refund me", "question": "Which team?",
            "options": {"billing": "charges, invoices, refunds", "travel": "flights and hotels"}})
        print("answer:", result.content[0].text)


asyncio.run(main())
