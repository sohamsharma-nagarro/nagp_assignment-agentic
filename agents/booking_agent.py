"""Booking specialist; MCP access is restricted to booking tools."""
from __future__ import annotations
import re
from datetime import date
from mcp_server.client import MCPToolClient


class BookingAgent:
    allowed = frozenset({"get_booking", "booking_action", "create_booking"})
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

    @staticmethod
    def _parse_dates(text: str):
        """Return ISO start/end dates when two unambiguous date strings are present."""
        candidates = re.findall(
            r"\b(?:\d{4}-\d{1,2}-\d{1,2}|\d{1,2}/\d{1,2}/\d{4}|"
            r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
            r"jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
            r"\s+\d{1,2}(?:,?\s+\d{4})?)\b",
            text,
            flags=re.I,
        )
        parsed = []
        for value in candidates:
            cleaned = value.replace(",", "")
            formats = ("%Y-%m-%d", "%m/%d/%Y", "%B %d %Y", "%b %d %Y", "%B %d", "%b %d")
            for fmt in formats:
                try:
                    dt = date.strptime(cleaned, fmt) if hasattr(date, "strptime") else None
                    if dt is None:
                        from datetime import datetime
                        dt = datetime.strptime(cleaned, fmt).date()
                    if "%Y" not in fmt:
                        dt = dt.replace(year=date.today().year)
                        if dt < date.today():
                            dt = dt.replace(year=dt.year + 1)
                    parsed.append(dt.isoformat())
                    break
                except ValueError:
                    continue
        return parsed[:2] if len(parsed) >= 2 else None

    def handle(self, instruction, ctx, invoke_tool=None):
        text = instruction.casefold()
        wants_new = bool(re.search(r"\b(?:book(?:ing)?|reserve|reservation)\b", text)) and bool(
            re.search(r"\b(?:new|create|make|book|reserve|reservation|another)\b", text)
        )
        if wants_new:
            dates = self._parse_dates(text)
            if not dates:
                return "What are your check-in and check-out dates? Please provide both dates, for example: 2026-12-10 to 2026-12-12. Room assignment will use your authenticated app profile."
            checkin, checkout = dates
            if checkin >= checkout:
                return "The check-out date must be after the check-in date. Please provide a valid date range."
            self._proposal = {"action": "create_booking", "checkin": checkin, "checkout": checkout}
            return {"approval_required": True, "proposal": f"Please confirm a new booking for room {ctx.room}, from {checkin} through {checkout}. Reply APPROVE or REJECT."}

        args = {"guest_id": ctx.guest_id, "room": str(ctx.room)}
        booking = self._call("get_booking", args, invoke_tool)
        if isinstance(booking, dict) and booking.get("error"):
            return booking["error"]

        action_match = re.search(
            r"\b(?:check me out|check out(?: of)?(?: my)?(?: room)?|i(?:'ll| will)? check out|"
            r"check me in|check in(?: to)?(?: my)?(?: room)?|i(?:'ll| will)? check in|"
            r"(?:i am |i'm )?checking (?:in|out)|(?:i am |i'm )?check(?:ing)? (?:in|out))\b",
            text,
        )
        if action_match:
            phrase = action_match.group(0)
            action = "checkout" if re.search(r"\bout\b", phrase) else "checkin"
            expected = "checked-in" if action == "checkout" else "booked"
            if booking["status"] != expected:
                verb = "check out" if action == "checkout" else "check in"
                return f"I can't {verb}: your booking status is {booking['status']}."
            time_match = re.search(r"\b(\d{1,2}(?::\d{2})?\s*(?:am|pm))\b", text)
            when = time_match.group(1).strip() if time_match else "the requested time"
            self._proposal = {"action": action, "when": when}
            verb = "check out" if action == "checkout" else "check in"
            return {"approval_required": True, "proposal": f"Please confirm: you want to {verb} for your booking in room {ctx.room} {when}."}
        return f"Booking for {booking['name']}: room {booking['room']}, check-in {booking['checkin']}, checkout {booking['checkout']}, status {booking['status']}."

    def resume_approved(self, ctx, invoke_tool):
        if not self._proposal:
            return {"error": "There is no booking action awaiting approval."}
        proposal, self._proposal = self._proposal, None
        action = proposal.pop("action")
        if action == "create_booking":
            args = {"guest_id": ctx.guest_id, "guest_name": getattr(ctx, "guest_name", "Guest"), "room": str(ctx.room), **proposal}
            return self._call("create_booking", args, invoke_tool)
        args = {"guest_id": ctx.guest_id, "room": str(ctx.room), "action": action, **proposal}
        return self._call("booking_action", args, invoke_tool)
