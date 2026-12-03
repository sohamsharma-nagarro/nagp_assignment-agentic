"""Authenticated guest context supplied by the app, never parsed from chat."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Context:
    guest_id: str = "G001"
    room: str = "305"
    guest_name: str = "Guest"
