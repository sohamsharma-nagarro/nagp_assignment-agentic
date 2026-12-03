"""Trusted identity delivered by the application's authentication layer."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Context:
    guest_id: str
    room: str
    guest_name: str = ""

    @property
    def authenticated(self) -> bool:
        return bool(self.guest_id.strip() and str(self.room).strip())

    def validate(self) -> None:
        if not self.authenticated:
            raise ValueError("An authenticated guest session is required.")
