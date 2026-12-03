"""MCP server exposing the four specialist-owned hostel tools."""
from __future__ import annotations
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from fastmcp import FastMCP

ROOT = Path(__file__).resolve().parents[1]
server = FastMCP("Sunrise Hostel Tools")


def _read(name):
    with (ROOT / "data" / name).open(encoding="utf-8") as f:
        return json.load(f)


def _booking(guest_id, room):
    record = next((b for b in _read("bookings.json") if b["guest_id"] == guest_id), None)
    if not record:
        return None
    if record["room"] != str(room):
        return None
    return record


@server.tool
async def get_booking(guest_id: str, room: str) -> dict:
    """Return the authenticated guest's own booking only."""
    record = _booking(guest_id, room)
    return record or {"error": "I couldn't find a booking for your authenticated guest and room."}


@server.tool
async def booking_action(guest_id: str, room: str, action: str, when: str) -> dict:
    """Execute a previously approved check-in or check-out request."""
    record = _booking(guest_id, room)
    if not record:
        return {"error": "I couldn't find a booking for your authenticated guest and room."}
    expected = "checked-in" if action == "checkout" else "booked"
    if action not in {"checkout", "checkin"} or record["status"] != expected:
        return {"error": f"That {action} action is not allowed for booking status {record['status']}."}
    # Mock system: acknowledge the approved operation without changing the source fixture.
    return {"status": "confirmed", "action": action, "room": room, "when": when}


@server.tool
async def get_menu(guest_id: str, room: str) -> dict:
    """List menu, stock, allergens, prices, and whether the kitchen is open now."""
    if not _booking(guest_id, room):
        return {"error": "I couldn't verify your room booking, so I can't access kitchen service."}
    menu = _read("menu.json")
    hours = _read("kitchen_hours.json")
    now = datetime.now(ZoneInfo("Asia/Kolkata")).time()
    open_now = any(datetime.strptime(v["open"], "%H:%M").time() <= now < datetime.strptime(v["close"], "%H:%M").time() for v in hours.values())
    return {"items": menu, "hours": hours, "open_now": open_now}


@server.tool
async def order_food(guest_id: str, room: str, items: list[str], preview: bool = False) -> dict:
    """Validate an order or place it after approval; room is derived from app context."""
    if not _booking(guest_id, room):
        return {"error": "I couldn't verify your room booking, so I can't place an order."}
    menu = _read("menu.json")
    hours = _read("kitchen_hours.json")
    now = datetime.now(ZoneInfo("Asia/Kolkata")).time()
    open_now = any(datetime.strptime(v["open"], "%H:%M").time() <= now < datetime.strptime(v["close"], "%H:%M").time() for v in hours.values())
    if not open_now:
        return {"error": "The kitchen is closed now, so I can't place this order."}
    selected = []
    for name in items:
        found = next((m for m in menu if m["name"].casefold() == name.casefold()), None)
        if not found:
            return {"error": f"I couldn't find {name!r} on the menu."}
        if found["stock"] <= 0:
            return {"error": f"{found['name']} is out of stock; I can't place this order."}
        selected.append(found)
    total = sum(i["price"] for i in selected)
    if preview:
        return {"status": "validated", "room": room, "items": items, "total": total}
    return {"status": "confirmed", "room": room, "items": items, "total": total}


def main():
    """Run as a standalone MCP server over stdio: python -m mcp_server.server."""
    server.run()

if __name__ == "__main__":
    main()
