"""Environment-driven runtime policy; mock business data lives under data/."""
from __future__ import annotations
import os

MAX_MODEL_CALLS = int(os.getenv("MAX_MODEL_CALLS", "5"))
MAX_TOOL_CALLS = int(os.getenv("MAX_TOOL_CALLS", "3"))
KITCHEN_TIMEZONE = os.getenv("KITCHEN_TIMEZONE", "Asia/Kolkata")
GUEST_ID_PREFIX = os.getenv("GUEST_ID_PREFIX", "G")
GUEST_ID_WIDTH = int(os.getenv("GUEST_ID_WIDTH", "3"))
HOSTEL_ADMIN_TOKEN = os.getenv("HOSTEL_ADMIN_TOKEN", "")
APPROVAL_REQUIRED = {
    "booking_action": True,
    "order_food": True,
    "admin_add_guest": True,
}
