"""Booking specialist with code-enforced MCP allow-list."""
from __future__ import annotations
import re
from datetime import date, datetime, timedelta
from mcp_server.client import MCPToolClient


class BookingAgent:
    allowed = frozenset({"get_booking", "booking_action", "create_booking"})

    def __init__(self):
        self.client = MCPToolClient("booking", self.allowed)
        self._proposal = None

    def call_tool(self, name, arguments):
        if name not in self.allowed:
            raise PermissionError(f"Booking specialist is not allowed to use {name}.")
        return self.client.call(name, arguments)

    def _call(self, name, args, invoke_tool):
        return invoke_tool("booking", name, args) if invoke_tool else self.call_tool(name, args)

    @staticmethod
    def _parse_explicit_iso_dates(text):
        values = re.findall(r"\b\d{4}-\d{1,2}-\d{1,2}\b", text)
        parsed = []
        for value in values:
            try:
                parsed.append(datetime.strptime(value, "%Y-%m-%d").date().isoformat())
            except ValueError:
                continue
        return parsed[:2] if len(parsed) >= 2 else None

    def handle(self, instruction, ctx, invoke_tool=None):
        text = instruction.casefold()
        wants_create = bool(re.search(r"\b(?:create|make|book|reserve|new)\b.{0,30}\b(?:booking|room|reservation)\b", text))
        if wants_create:
            dates = self._parse_explicit_iso_dates(text)
            if not dates:
                return "What are your check-in and check-out dates? Please provide both in YYYY-MM-DD format."
            checkin, checkout = dates
            if checkin >= checkout:
                return "The check-out date must be after the check-in date."
            self._proposal = {"action": "create_booking", "checkin": checkin, "checkout": checkout}
            return {"approval_required": True, "proposal": f"Please confirm a new booking for room {ctx.room} from {checkin} through {checkout}."}

        booking = self._call("get_booking", {"guest_id": ctx.guest_id, "room": str(ctx.room)}, invoke_tool)
        if isinstance(booking, dict) and booking.get("error"):
            return booking["error"]

        action_match = re.search(r"\b(check me out|check out|checking out|check me in|check in|checking in)\b", text)
        if action_match:
            action = "checkout" if "out" in action_match.group(0) else "checkin"
            expected = "checked-in" if action == "checkout" else "booked"
            if booking["status"] != expected:
                verb = "check out" if action == "checkout" else "check in"
                return f"I can't {verb}: your booking status is {booking['status']}."
            time_match = re.search(r"\b(\d{1,2}(?::\d{2})?\s*(?:am|pm))\b", text)
            when = time_match.group(1).strip() if time_match else "the requested time"
            self._proposal = {"action": action, "when": when}
            verb = "check out" if action == "checkout" else "check in"
            return {"approval_required": True, "proposal": f"Please confirm: you want to {verb} in room {ctx.room} at {when}."}
        return f"Booking for {booking['name']}: room {booking['room']}, check-in {booking['checkin']}, checkout {booking['checkout']}, status {booking['status']}."

    def resume_approved(self, ctx, invoke_tool):
        if not self._proposal:
            return {"error": "There is no booking action awaiting approval."}
        proposal, self._proposal = self._proposal, None
        action = proposal.pop("action")
        if action == "create_booking":
            args = {"guest_id": ctx.guest_id, "guest_name": ctx.guest_name or "Guest", "room": str(ctx.room), **proposal}
            return self._call("create_booking", args, invoke_tool)
        args = {"guest_id": ctx.guest_id, "room": str(ctx.room), "action": action, **proposal}
        return self._call("booking_action", args, invoke_tool)
