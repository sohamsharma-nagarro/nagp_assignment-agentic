"""Booking specialist; only booking MCP tools are exposed to this agent."""
from __future__ import annotations
import re
from core.context import Context
from mcp_server.client import MCPToolClient


class BookingAgent:
    allowed = frozenset({"get_booking", "booking_action"})
    system_prompt = "Handle only the authenticated guest's booking. Never infer identity from guest text."

    def __init__(self):
        self.client = MCPToolClient("booking", self.allowed)
        self._proposal: dict | None = None

    def reset_request(self):
        pass

    def call_tool(self, name, arguments):
        if name not in self.allowed:
            raise PermissionError(f"Booking specialist is not allowed to use {name}.")
        return self.client.call(name, arguments)

    def _tool(self, name, ctx):
        return self.call_tool(name, {"guest_id": ctx.guest_id, "room": ctx.room})

    def handle(self, instruction, ctx, invoke_tool=None):
        text = instruction.lower()
        booking = self._tool("get_booking", ctx)
        if isinstance(booking, dict) and booking.get("error"):
            return booking["error"]
        wants_checkout = "checkout" in text or "check-out" in text or "check out" in text
        wants_checkin = "check-in" in text or "checkin" in text or "check in" in text
        if wants_checkout or wants_checkin:
            if wants_checkout and wants_checkin:
                return "Do you want to check in or check out?"
            action = "checkout" if wants_checkout else "checkin"
            if action == "checkout" and booking["status"] != "checked-in":
                return f"I can't check you out: your booking status is {booking['status']}."
            if action == "checkin" and booking["status"] != "booked":
                return f"I can't check you in: your booking status is {booking['status']}."
            time_match = re.search(r"\b(?:at\s+)?(\d{1,2}(?::\d{2})?\s*(?:am|pm))\b", text)
            when = time_match.group(1).strip() if time_match else "the requested time"
            self._proposal = {"action": action, "when": when}
            return {"approval_required": True, "proposal": f"Please confirm: {action} guest {booking['name']} from room {ctx.room} {when}."}
        return f"Booking for {booking['name']}: room {booking['room']}, check-in {booking['checkin']}, checkout {booking['checkout']}, status {booking['status']}."

    def resume_approved(self, result, ctx, invoke_tool):
        if not self._proposal:
            return "There is no booking action awaiting approval."
        p = self._proposal
        self._proposal = None
        return self.call_tool("booking_action", {"guest_id": ctx.guest_id, "room": ctx.room, "action": p["action"], "when": p["when"]})
