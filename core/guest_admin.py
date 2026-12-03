"""Authorized standalone guest-administration CLI. Never expose this to guest chat."""
from __future__ import annotations
import asyncio
import getpass
from fastmcp import Client
from mcp_server.server import server


async def _add_guest(name, checkin, checkout, token):
    async with Client(server) as client:
        available = {tool.name for tool in await client.list_tools()}
        if "admin_add_guest" not in available:
            raise RuntimeError("Guest administration MCP tool is unavailable.")
        result = await client.call_tool("admin_add_guest", {
            "name": name, "checkin": checkin, "checkout": checkout, "admin_token": token,
        })
    if result.is_error:
        raise RuntimeError(str(result.content))
    structured = getattr(result, "structured_content", None)
    if structured is not None:
        return structured
    return result.content


def main():
    print("Authorized hostel guest creation (mock data).")
    token = getpass.getpass("Admin credential: ")
    name = input("Guest full name: ").strip()
    checkin = input("Check-in date (YYYY-MM-DD): ").strip()
    checkout = input("Check-out date (YYYY-MM-DD): ").strip()
    result = asyncio.run(_add_guest(name, checkin, checkout, token))
    if isinstance(result, dict) and result.get("error"):
        raise SystemExit(result["error"])
    print(f"Guest added: {result['guest_id']} — {result['name']}, room {result['room']}, {result['checkin']} to {result['checkout']} ({result['status']}).")

if __name__ == "__main__":
    main()
