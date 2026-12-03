"""MCP tool server for fictional Sunrise Hostel data."""
from __future__ import annotations
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from fastmcp import FastMCP

ROOT = Path(__file__).resolve().parents[1]
server = FastMCP("Sunrise Hostel Tools")
_runtime_status: dict[str, str] = {}
_runtime_bookings: dict[str, dict] = {}


def _read(name):
    with (ROOT / "data" / name).open(encoding="utf-8") as f:
        return json.load(f)


def _booking(guest_id, room):
    record = _runtime_bookings.get(guest_id)
    if record is None:
        record = next((b.copy() for b in _read("bookings.json") if b["guest_id"] == guest_id), None)
    if not record or record["room"] != str(room):
        return None
    record = record.copy()
    if guest_id in _runtime_status:
        record["status"] = _runtime_status[guest_id]
    return record


def _open_now(hours):
    now = datetime.now(ZoneInfo("Asia/Kolkata")).time()
    return any(datetime.strptime(v["open"], "%H:%M").time() <= now < datetime.strptime(v["close"], "%H:%M").time() for v in hours.values())


@server.tool
async def get_booking(guest_id: str, room: str) -> dict:
    """Return only the authenticated guest's own booking."""
    record = _booking(guest_id, room)
    return record or {"error": "I couldn't find a booking for your authenticated guest and room."}


@server.tool
async def booking_action(guest_id: str, room: str, action: str, when: str) -> dict:
    """Execute a guest-approved check-in or check-out action."""
    record = _booking(guest_id, room)
    if not record:
        return {"error": "I couldn't find a booking for your authenticated guest and room."}
    expected = "checked-in" if action == "checkout" else "booked"
    if action not in {"checkout", "checkin"} or record["status"] != expected:
        return {"error": f"That {action} action is not allowed for booking status {record['status']}."}
    _runtime_status[guest_id] = "checked-out" if action == "checkout" else "checked-in"
    return {"status": "confirmed", "action": action, "room": str(room), "when": when}


@server.tool
async def create_booking(guest_id: str, guest_name: str, room: str, checkin: str, checkout: str) -> dict:
    """Create a mock booking after approval, using identity and room from the app context."""
    try:
        start = datetime.strptime(checkin, "%Y-%m-%d").date()
        end = datetime.strptime(checkout, "%Y-%m-%d").date()
    except ValueError:
        return {"error": "Booking dates must use YYYY-MM-DD."}
    if start >= end:
        return {"error": "The check-out date must be after the check-in date."}
    existing = _booking(guest_id, room)
    if existing and existing["status"] in {"booked", "checked-in"}:
        return {"error": "You already have an active booking. Please manage that booking instead of creating another."}
    records = _read("bookings.json") + list(_runtime_bookings.values())
    for other in records:
        if other["room"] != str(room) or other["guest_id"] == guest_id or other["status"] == "checked-out":
            continue
        other_start = datetime.strptime(other["checkin"], "%Y-%m-%d").date()
        other_end = datetime.strptime(other["checkout"], "%Y-%m-%d").date()
        if start < other_end and other_start < end:
            return {"error": "That room is already booked for some of those dates. Please contact the front desk for availability."}
    record = {"guest_id": guest_id, "name": guest_name, "room": str(room), "checkin": checkin, "checkout": checkout, "status": "booked"}
    _runtime_bookings[guest_id] = record
    _runtime_status.pop(guest_id, None)
    return {"status": "confirmed", "action": "create_booking", "room": str(room), "checkin": checkin, "checkout": checkout}


@server.tool
async def get_menu(guest_id: str, room: str) -> dict:
    """Return menu, stock, allergens, hours, and kitchen availability."""
    if not _booking(guest_id, room):
        return {"error": "I couldn't verify your room booking, so I can't access kitchen service."}
    menu, hours = _read("menu.json"), _read("kitchen_hours.json")
    return {"items": menu, "hours": hours, "open_now": _open_now(hours)}


@server.tool
async def order_food(guest_id: str, room: str, items: list[str], preview: bool = False) -> dict:
    """Validate an order or place it after approval; identity and room come from app context."""
    if not _booking(guest_id, room):
        return {"error": "I couldn't verify your room booking, so I can't place an order."}
    menu, hours = _read("menu.json"), _read("kitchen_hours.json")
    if not _open_now(hours):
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
        return {"status": "validated", "room": str(room), "items": items, "total": total}
    return {"status": "confirmed", "room": str(room), "items": items, "total": total}


def main():
    server.run()

if __name__ == "__main__":
    main()
