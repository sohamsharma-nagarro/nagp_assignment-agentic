"""Runtime configuration loaded from environment with safe demo fallbacks."""
from __future__ import annotations
import os

MAX_MODEL_CALLS = int(os.getenv("MAX_MODEL_CALLS", "5"))
MAX_TOOL_CALLS = int(os.getenv("MAX_TOOL_CALLS", "3"))
KITCHEN_TIMEZONE = os.getenv("KITCHEN_TIMEZONE", "Asia/Kolkata")
APPROVAL_REQUIRED = {
    "booking_action": True,
    "create_booking": True,
    "checkout_guest": True,
    "order_food": True,
}
