"""MCP tool server for mock Sunrise Hostel data."""
from __future__ import annotations
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from fastmcp import FastMCP
from config import KITCHEN_TIMEZONE

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
server = FastMCP("Sunrise Hostel Tools")
_runtime_status: dict[str, str] = {}
_runtime_bookings: dict[str, dict] = {}


def _read(name):
    with (DATA_DIR / name).open(encoding="utf-8") as f:
        return json.load(f)


def _all_bookings():
    return _read("bookings.json") + list(_runtime_bookings.values())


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
    now = datetime.now(ZoneInfo(KITCHEN_TIMEZONE)).time()
    return any(datetime.strptime(v["open"], "%H:%M").time() <= now < datetime.strptime(v["close"], "%H:%M").time() for v in hours.values())


def _allocate_guest_and_room(checkin: str, checkout: str):
    start, end = datetime.strptime(checkin, "%Y-%m-%d").date(), datetime.strptime(checkout, "%Y-%m-%d").date()
    rooms = sorted({str(room) for room in _read("rooms.json")["rooms"]}, key=lambda room: (int(room), room))
    occupied = set()
    for booking in _all_bookings():
        if booking["status"] not in {"booked", "checked-in"}:
            continue
        existing_start = datetime.strptime(booking["checkin"], "%Y-%m-%d").date()
        existing_end = datetime.strptime(booking["checkout"], "%Y-%m-%d").date()
        if start < existing_end and existing_start < end:
            occupied.add(str(booking["room"]))
    available = next((room for room in rooms if room not in occupied), None)
    if available is None:
        return None, None
    ids = []
    for booking in _all_bookings():
        guest_id = str(booking.get("guest_id", ""))
        if guest_id.startswith("G") and guest_id[1:].isdigit():
            ids.append(int(guest_id[1:]))
    next_id = max(ids, default=0) + 1
    width = max((len(str(value)) for value in ids), default=3)
    return f"G{next_id:0{width}d}", available


@server.tool
async def get_booking(guest_id: str, room: str) -> dict:
    """Return only the authenticated guest's own booking."""
    record = _booking(guest_id, room)
    return record or {"error": "I couldn't find a booking for your authenticated guest and room."}


@server.tool
async def booking_action(guest_id: str, room: str, action: str, when: str) -> dict:
    record = _booking(guest_id, room)
    if not record:
        return {"error": "I couldn't find a booking for your authenticated guest and room."}
    expected = "checked-in" if action == "checkout" else "booked"
    if action not in {"checkout", "checkin"} or record["status"] != expected:
        return {"error": f"That {action} action is not allowed for booking status {record['status']}."}
    _runtime_status[guest_id] = "checked-out" if action == "checkout" else "checked-in"
    return {"status": "confirmed", "action": action, "room": str(room), "when": when}


@server.tool
async def register_guest(name: str, checkin: str, checkout: str, preview: bool = True,
                         expected_guest_id: str = "", expected_room: str = "") -> dict:
    """Preview or create a new guest booking; server assigns the next ID and free room."""
    clean_name = " ".join(name.split()).strip()
    if not clean_name:
        return {"error": "Please provide the guest's name."}
    try:
        start = datetime.strptime(checkin, "%Y-%m-%d").date()
        end = datetime.strptime(checkout, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return {"error": "Check-in and check-out dates must use YYYY-MM-DD."}
    if start >= end:
        return {"error": "The check-out date must be after the check-in date."}
    guest_id, room = _allocate_guest_and_room(checkin, checkout)
    if room is None:
        return {"error": "No room is available for those dates. Please choose different dates or contact the front desk."}
    if not preview and (expected_guest_id != guest_id or str(expected_room) != room):
        return {"error": "Availability changed while awaiting approval. Please submit the check-in request again to see the current guest ID and room."}
    if preview:
        return {"status": "available", "guest_id": guest_id, "room": room, "name": clean_name, "checkin": checkin, "checkout": checkout}
    record = {"guest_id": guest_id, "name": clean_name, "room": room, "checkin": checkin, "checkout": checkout, "status": "checked-in"}
    _runtime_bookings[guest_id] = record
    return {"status": "confirmed", "action": "register_guest", **record}


@server.tool
async def create_booking(guest_id: str, guest_name: str, room: str, checkin: str, checkout: str) -> dict:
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
    records = _all_bookings()
    for other in records:
        if other["room"] != str(room) or other["guest_id"] == guest_id or other["status"] == "checked-out":
            continue
        other_start = datetime.strptime(other["checkin"], "%Y-%m-%d").date()
        other_end = datetime.strptime(other["checkout"], "%Y-%m-%d").date()
        if start < other_end and other_start < end:
            return {"error": "That room is already booked for those dates. Please choose different dates."}
    record = {"guest_id": guest_id, "name": guest_name or "Guest", "room": str(room), "checkin": checkin, "checkout": checkout, "status": "booked"}
    _runtime_bookings[guest_id] = record
    _runtime_status.pop(guest_id, None)
    return {"status": "confirmed", "action": "create_booking", "room": str(room), "checkin": checkin, "checkout": checkout}


@server.tool
async def get_menu(guest_id: str, room: str) -> dict:
    if not _booking(guest_id, room):
        return {"error": "I couldn't verify your room booking, so I can't access kitchen service."}
    menu, hours = _read("menu.json"), _read("kitchen_hours.json")
    return {"items": menu, "hours": hours, "open_now": _open_now(hours)}


@server.tool
async def order_food(guest_id: str, room: str, items: list[str], preview: bool = False) -> dict:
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
    return {"status": "validated" if preview else "confirmed", "room": str(room), "items": items, "total": total}


def main():
    server.run()

if __name__ == "__main__":
    main()
