"""Resolve a demo CLI login from the mock booking fixture.

This is convenience authentication for the fictional assignment only, not production auth.
A real deployment must inject identity from its verified login/session.
"""
import json
from pathlib import Path
from core.context import Context

BOOKINGS_FILE = Path(__file__).resolve().parents[1] / "data" / "bookings.json"


def authenticate_demo_guest(guest_id: str) -> Context | None:
    with BOOKINGS_FILE.open(encoding="utf-8") as source:
        bookings = json.load(source)
    record = next((item for item in bookings if item["guest_id"].casefold() == guest_id.strip().casefold()), None)
    if not record:
        return None
    if record.get("status") == "checked-out":
        return None
    return Context(guest_id=record["guest_id"], room=str(record["room"]), guest_name=record["name"])
