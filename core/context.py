"""Authenticated guest context supplied by the app; chat cannot replace these values."""
from dataclasses import dataclass
import os

@dataclass(frozen=True)
class Context:
    guest_id: str = os.getenv("HOSTEL_GUEST_ID", "")
    room: str = os.getenv("HOSTEL_ROOM", "")
    guest_name: str = os.getenv("HOSTEL_GUEST_NAME", "")

    def validate(self) -> None:
        if not self.guest_id or not self.room:
            raise ValueError("Authenticated guest_id and room are required; provide them through the app/session.")
