"""Authenticated guest context; new guests are assigned identity by registration."""
from dataclasses import dataclass
import os

@dataclass
class Context:
    guest_id: str = ""
    room: str = ""
    guest_name: str = ""

    def __post_init__(self):
        self.guest_id = self.guest_id or os.getenv("HOSTEL_GUEST_ID", "")
        self.room = self.room or os.getenv("HOSTEL_ROOM", "")
        self.guest_name = self.guest_name or os.getenv("HOSTEL_GUEST_NAME", "")

    @property
    def authenticated(self) -> bool:
        return bool(self.guest_id and self.room)

    def validate(self) -> None:
        if not self.authenticated:
            raise ValueError("An authenticated guest_id and room are required for this request.")

    def authenticate(self, guest_id: str, room: str, guest_name: str) -> None:
        """Set identity only from the successful server registration response."""
        if not guest_id or not room:
            raise ValueError("Registration response did not contain a guest id and room.")
        self.guest_id, self.room, self.guest_name = str(guest_id), str(room), guest_name
