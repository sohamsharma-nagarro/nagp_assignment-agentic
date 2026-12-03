"""MCP client adapter. Specialists discover tools over the MCP protocol, in-process."""
from __future__ import annotations
import asyncio
import json
from fastmcp import Client
from mcp_server.server import server


class MCPToolClient:
    def __init__(self, specialist: str, allowlist):
        self.specialist = specialist
        self.allowlist = frozenset(allowlist)

    def list_tools(self):
        return asyncio.run(self._list_tools())

    async def _list_tools(self):
        async with Client(server) as client:
            tools = await client.list_tools()
        return [tool for tool in tools if tool.name in self.allowlist]

    def call(self, name: str, arguments: dict):
        if name not in self.allowlist:
            raise PermissionError(f"{self.specialist} specialist cannot access tool {name!r}.")
        return asyncio.run(self._call(name, arguments))

    async def _call(self, name, arguments):
        async with Client(server) as client:
            available = {tool.name for tool in await client.list_tools()}
            if name not in available:
                raise LookupError(f"MCP server does not expose {name!r}.")
            result = await client.call_tool(name, arguments)
        if result.is_error:
            raise RuntimeError(f"MCP tool {name} failed: {result.content}")
        # FastMCP returns structured data; text fallback keeps the adapter version tolerant.
        structured = getattr(result, "structured_content", None)
        if structured is not None:
            return structured
        for block in result.content:
            if getattr(block, "text", None):
                try:
                    return json.loads(block.text)
                except json.JSONDecodeError:
                    return block.text
        return None
