"""Booking specialist; only booking-domain tools are made available via MCP."""
from __future__ import annotations
import re
from datetime import datetime
from mcp_server.client import MCPToolClient


class BookingAgent:
    allowed = frozenset({"get_booking", "booking_action"})

    def __init__(self):
        self.client = MCPToolClient("booking", self.allowed)
        self._proposal = None

    def call_tool(self, name, arguments):
        if name not in self.allowed:
            raise PermissionError(f"Booking specialist cannot access {name!r}.")
        return self.client.call(name, arguments)

    def _call(self, name, arguments, invoke_tool):
        return invoke_tool("booking", name, arguments) if invoke_tool else self.call_tool(name, arguments)

    def handle(self, instruction, ctx, invoke_tool=None):
        text = instruction.casefold()
        booking = self._call("get_booking", {"guest_id": ctx.guest_id, "room": str(ctx.room)}, invoke_tool)
        if booking.get("error"):
            return booking["error"]
        checkout_match = re.search(r"\b(?:check\s*me\s*out|checking\s*out|check\s*out|check[- ]?out|checkout)\b", text)
        checkin_match = re.search(r"\b(?:checking\s*in|check\s*in|check[- ]?in|checkin)\b", text)
        action_match = checkout_match or checkin_match
        read_request = bool(re.search(r"\b(?:when|what|which|date|where)\b.{0,40}\b(?:checkout|check.?out|checkin|check.?in)\b", text))
        action_requested = bool(action_match) and not read_request
        if action_requested:
            action = "checkout" if re.search(r"\bout\b", action_match.group(0)) else "checkin"
            expected = "checked-in" if action == "checkout" else "booked"
            if booking["status"] != expected:
                return f"I can't {action}: your booking status is {booking['status']}."
            time_match = re.search(r"\b\d{1,2}(?::\d{2})?\s*(?:am|pm)\b", text)
            when = time_match.group(0) if time_match else "the requested time"
            self._proposal = {"action": action, "when": when}
            verb = "check out" if action == "checkout" else "check in"
            return {"approval_required": True, "proposal": f"Please confirm: {verb} from room {ctx.room} {when}."}
        return f"Booking for {booking['name']}: room {booking['room']}, check-in {booking['checkin']}, checkout {booking['checkout']}, status {booking['status']}."

    def resume_approved(self, ctx, invoke_tool):
        if not self._proposal:
            return {"error": "There is no booking action awaiting approval."}
        proposal, self._proposal = self._proposal, None
        return self._call("booking_action", {"guest_id": ctx.guest_id, "room": str(ctx.room), **proposal}, invoke_tool)
