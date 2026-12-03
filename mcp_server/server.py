"""FastMCP tools for booking, guest administration, and kitchen service.

All persisted business records are mock JSON fixtures. Admin guest creation is a
separate privileged MCP operation and is never exposed to either guest specialist.
"""
from __future__ import annotations
import hmac
import json
import os
import tempfile
import threading
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from fastmcp import FastMCP
from config import GUEST_ID_PREFIX, GUEST_ID_WIDTH, HOSTEL_ADMIN_TOKEN, KITCHEN_TIMEZONE

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
server = FastMCP("Sunrise Hostel MCP")
_FILE_LOCK = threading.RLock()


def _read(name):
    with (DATA_DIR / name).open(encoding="utf-8") as source:
        return json.load(source)


def _write(name, value):
    """Atomically replace a mock JSON file to avoid partial writes."""
    target = DATA_DIR / name
    with _FILE_LOCK:
        fd, tmp_name = tempfile.mkstemp(prefix=target.name, suffix=".tmp", dir=DATA_DIR)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as target_file:
                json.dump(value, target_file, indent=2)
                target_file.write("\n")
            os.replace(tmp_name, target)
        finally:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)


def _all_bookings():
    return _read("bookings.json")


def _booking(guest_id, room):
    return next((b for b in _all_bookings() if b["guest_id"] == guest_id and str(b["room"]) == str(room)), None)


def _valid_dates(checkin, checkout):
    try:
        start = datetime.strptime(checkin, "%Y-%m-%d").date()
        end = datetime.strptime(checkout, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None
    return (start, end) if start < end else None


def _available_room(checkin, checkout, bookings):
    dates = _valid_dates(checkin, checkout)
    if not dates:
        return None
    start, end = dates
    rooms = [str(room) for room in _read("rooms.json")["rooms"]]
    for room in rooms:
        collision = False
        for booking in bookings:
            if str(booking["room"]) != room or booking["status"] == "checked-out":
                continue
            existing = _valid_dates(booking["checkin"], booking["checkout"])
            if existing and start < existing[1] and existing[0] < end:
                collision = True
                break
        if not collision:
            return room
    return None


def _next_guest_id(bookings):
    ids = []
    for booking in bookings:
        guest_id = str(booking.get("guest_id", ""))
        suffix = guest_id[len(GUEST_ID_PREFIX):] if guest_id.startswith(GUEST_ID_PREFIX) else ""
        if suffix.isdigit():
            ids.append(int(suffix))
    width = max(GUEST_ID_WIDTH, max((len(str(value)) for value in ids), default=0))
    return f"{GUEST_ID_PREFIX}{max(ids, default=0) + 1:0{width}d}"


def _kitchen_open(hours):
    now = datetime.now(ZoneInfo(KITCHEN_TIMEZONE)).time()
    return any(datetime.strptime(period["open"], "%H:%M").time() <= now < datetime.strptime(period["close"], "%H:%M").time() for period in hours.values())


@server.tool
async def get_booking(guest_id: str, room: str) -> dict:
    """Read the authenticated guest's own booking only."""
    booking = _booking(guest_id, room)
    return booking or {"error": "I couldn't find a booking for your authenticated guest and room."}


@server.tool
async def booking_action(guest_id: str, room: str, action: str, when: str) -> dict:
    """Perform a guest-approved check-in or checkout on the authenticated booking."""
    with _FILE_LOCK:
        bookings = _all_bookings()
        record = next((b for b in bookings if b["guest_id"] == guest_id and str(b["room"]) == str(room)), None)
        if not record:
            return {"error": "I couldn't find a booking for your authenticated guest and room."}
        allowed_states = {"checkin": "booked", "checkout": "checked-in"}
        if action not in allowed_states or record["status"] != allowed_states[action]:
            return {"error": f"That {action} action is not allowed for booking status {record['status']}."}
        record["status"] = "checked-in" if action == "checkin" else "checked-out"
        _write("bookings.json", bookings)
        return {"status": "confirmed", "action": action, "room": str(room), "when": when}


@server.tool
async def get_menu(guest_id: str, room: str) -> dict:
    """Show menu, current stock, allergens, prices, meal hours and open status."""
    if not _booking(guest_id, room):
        return {"error": "I couldn't verify your room booking, so I can't access kitchen service."}
    menu, hours = _read("menu.json"), _read("kitchen_hours.json")
    return {"items": menu, "hours": hours, "open_now": _kitchen_open(hours)}


@server.tool
async def order_food(guest_id: str, room: str, items: list[str], preview: bool = False) -> dict:
    """Validate an order or place it after guest approval; decrements mock stock."""
    if not _booking(guest_id, room):
        return {"error": "I couldn't verify your room booking, so I can't place an order."}
    with _FILE_LOCK:
        menu, hours = _read("menu.json"), _read("kitchen_hours.json")
        if not _kitchen_open(hours):
            return {"error": "The kitchen is closed now, so I can't place this order."}
        selected = []
        for name in items:
            found = next((item for item in menu if item["name"].casefold() == name.casefold()), None)
            if not found:
                return {"error": f"I couldn't find {name!r} on the menu."}
            if found["stock"] <= 0:
                return {"error": f"{found['name']} is out of stock; I can't place this order."}
            selected.append(found)
        total = sum(item["price"] for item in selected)
        if not preview:
            for item in selected:
                item["stock"] -= 1
            _write("menu.json", menu)
        return {"status": "validated" if preview else "confirmed", "room": str(room), "items": items, "total": total}


@server.tool
async def admin_add_guest(name: str, checkin: str, checkout: str, admin_token: str) -> dict:
    """Privileged guest creation. Requires server-configured admin token; not a guest tool."""
    if not HOSTEL_ADMIN_TOKEN or not hmac.compare_digest(admin_token, HOSTEL_ADMIN_TOKEN):
        return {"error": "Unauthorized: a valid hostel administrator credential is required."}
    clean_name = " ".join(name.split())
    if not clean_name:
        return {"error": "Guest name is required."}
    dates = _valid_dates(checkin, checkout)
    if not dates:
        return {"error": "Check-in and check-out dates must be valid YYYY-MM-DD values, with checkout after check-in."}
    with _FILE_LOCK:
        bookings = _all_bookings()
        room = _available_room(checkin, checkout, bookings)
        if room is None:
            return {"error": "No room is available for those dates."}
        guest_id = _next_guest_id(bookings)
        record = {"guest_id": guest_id, "name": clean_name, "room": room, "checkin": checkin, "checkout": checkout, "status": "booked"}
        bookings.append(record)
        _write("bookings.json", bookings)
    return {"status": "confirmed", "action": "admin_add_guest", **record}


def main():
    server.run()

if __name__ == "__main__":
    main()
