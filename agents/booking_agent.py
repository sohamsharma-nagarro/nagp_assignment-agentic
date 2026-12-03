"""Booking specialist; MCP access is restricted to booking tools."""
from __future__ import annotations
import re
from mcp_server.client import MCPToolClient


class BookingAgent:
    allowed = frozenset({"get_booking", "booking_action"})
    system_prompt = "Handle only the authenticated guest's booking. Never infer identity from guest text."

    def __init__(self):
        self.client = MCPToolClient("booking", self.allowed)
        self._proposal = None

    def call_tool(self, name, arguments):
        if name not in self.allowed:
            raise PermissionError(f"Booking specialist is not allowed to use {name}.")
        return self.client.call(name, arguments)

    def _call(self, name, args, invoke_tool):
        return invoke_tool("booking", name, args) if invoke_tool else self.call_tool(name, args)

    def handle(self, instruction, ctx, invoke_tool=None):
        text = instruction.casefold()
        args = {"guest_id": ctx.guest_id, "room": str(ctx.room)}
        booking = self._call("get_booking", args, invoke_tool)
        if isinstance(booking, dict) and booking.get("error"):
            return booking["error"]

        # A question about the checkout date is a read. Only explicit departure intent gates an action.
        action_match = re.search(r"\b(check me out|check out(?: of)?(?: my)?(?: room)?|i(?:'ll| will)? check out|check me in|check in(?: to)?(?: my)?(?: room)?|i(?:'ll| will)? check in)\b", text)
        if action_match:
            action = "checkout" if "out" in action_match.group(0) else "checkin"
            expected = "checked-in" if action == "checkout" else "booked"
            if booking["status"] != expected:
                return f"I can't {action} you: your booking status is {booking['status']}."
            time_match = re.search(r"\b(\d{1,2}(?::\d{2})?\s*(?:am|pm))\b", text)
            when = time_match.group(1).strip() if time_match else "the requested time"
            self._proposal = {"action": action, "when": when}
            verb = "check out" if action == "checkout" else "check in"
            return {"approval_required": True, "proposal": f"Please confirm: you want to {verb} from room {ctx.room} {when}."}
        return f"Booking for {booking['name']}: room {booking['room']}, check-in {booking['checkin']}, checkout {booking['checkout']}, status {booking['status']}."

    def resume_approved(self, ctx, invoke_tool):
        if not self._proposal:
            return {"error": "There is no booking action awaiting approval."}
        proposal, self._proposal = self._proposal, None
        args = {"guest_id": ctx.guest_id, "room": str(ctx.room), **proposal}
        return self._call("booking_action", args, invoke_tool)
