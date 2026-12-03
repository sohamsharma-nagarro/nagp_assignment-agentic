"""Booking specialist with an isolated MCP allow-list and guest registration flow."""
from __future__ import annotations
import re
from datetime import datetime
from mcp_server.client import MCPToolClient


class BookingAgent:
    allowed = frozenset({"get_booking", "booking_action", "create_booking", "register_guest"})

    def __init__(self):
        self.client = MCPToolClient("booking", self.allowed)
        self._proposal = None
        self._registration_draft = None

    @property
    def has_registration_draft(self):
        return self._registration_draft is not None

    def call_tool(self, name, arguments):
        if name not in self.allowed:
            raise PermissionError(f"Booking specialist is not allowed to use {name}.")
        return self.client.call(name, arguments)

    def _call(self, name, args, invoke_tool):
        return invoke_tool("booking", name, args) if invoke_tool else self.call_tool(name, args)

    @staticmethod
    def _parse_explicit_iso_dates(text):
        parsed = []
        for value in re.findall(r"\b\d{4}-\d{1,2}-\d{1,2}\b", text):
            try:
                parsed.append(datetime.strptime(value, "%Y-%m-%d").date().isoformat())
            except ValueError:
                continue
        return parsed[:2] if len(parsed) >= 2 else None

    @staticmethod
    def _extract_name(text):
        match = re.search(r"\bmy name is\s+(.+)", text, re.I)
        if not match:
            match = re.search(r"\bi am\s+([A-Za-z][A-Za-z '\-]{0,60})", text, re.I)
            if match and re.match(r"(?:checking|check|going|trying|looking)\b", match.group(1).strip(), re.I):
                match = None
        if not match:
            match = re.search(r"\bi['’]m\s+([A-Za-z][A-Za-z '\-]{0,60})", text, re.I)
        if match:
            value = match.group(1)
            value = re.split(r"\b(?:i am|i'm|i’m|checking|check in|check-in|check out|check-out|today|tomorrow|from|for)\b", value, maxsplit=1, flags=re.I)[0]
            return " ".join(re.findall(r"[A-Za-z][A-Za-z'\-]*", value)).strip()
        return None

    def _handle_registration(self, text, ctx, invoke_tool):
        draft = self._registration_draft or {"name": "", "checkin": "", "checkout": ""}
        name = self._extract_name(text)
        if name:
            draft["name"] = name
        dates = self._parse_explicit_iso_dates(text)
        if dates:
            draft["checkin"], draft["checkout"] = dates
        self._registration_draft = draft
        if not draft["name"]:
            return "Welcome! What is your full name? I will assign your guest ID and an available room after you provide your stay dates."
        if not draft["checkin"] or not draft["checkout"]:
            return f"Thanks, {draft['name']}. What are your check-in and check-out dates? Please provide both as YYYY-MM-DD. I'll assign an available room; a room number typed in chat won't be used to select one."
        if draft["checkin"] >= draft["checkout"]:
            return "The check-out date must be after the check-in date. Please provide both dates again as YYYY-MM-DD."
        result = self._call("register_guest", {"name": draft["name"], "checkin": draft["checkin"], "checkout": draft["checkout"], "preview": True}, invoke_tool)
        if isinstance(result, dict) and result.get("error"):
            return result["error"]
        self._proposal = {"action": "register_guest", "name": draft["name"], "checkin": draft["checkin"], "checkout": draft["checkout"], "guest_id": result["guest_id"], "room": result["room"]}
        self._registration_draft = None
        return {"approval_required": True, "proposal": f"Please confirm check-in for {result['name']} from {result['checkin']} through {result['checkout']}. The system will assign guest ID {result['guest_id']} and available room {result['room']}. Reply APPROVE or REJECT."}

    def handle(self, instruction, ctx, invoke_tool=None):
        text = instruction.casefold()
        wants_checkin = bool(re.search(r"\b(?:check(?:ing)?\s*[- ]?in|check me in|want to check in|trying to check in)\b", text))
        if not ctx.authenticated and (wants_checkin or self.has_registration_draft):
            return self._handle_registration(instruction, ctx, invoke_tool)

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

        # Accept common guest phrasing while keeping date questions read-only.
        action_match = re.search(
            r"\b(?:check\s*[- ]?me\s+out|check\s*out|checking\s*out|"
            r"(?:i\s+)?(?:will\s+be\s+)?check(?:ing)?\s*out|"
            r"check\s*[- ]?me\s+in|check\s*[- ]?in|checking\s*[- ]?in|"
            r"(?:i\s+)?(?:will\s+be\s+)?check(?:ing)?\s*[- ]?in)\b",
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
            date_match = re.search(r"\b(\d{1,2}[-/]\d{1,2}[-/]\d{4}|\d{4}-\d{1,2}-\d{1,2})\b", text)
            when_parts = [value.strip() for value in (date_match.group(1) if date_match else None, time_match.group(1) if time_match else None) if value]
            when = " at ".join(when_parts) if when_parts else "the requested time"
            self._proposal = {"action": action, "when": when}
            verb = "check out" if action == "checkout" else "check in"
            return {"approval_required": True, "proposal": f"Please confirm: you want to {verb} for your booking in room {ctx.room} {when}."}
        return f"Booking for {booking['name']}: room {booking['room']}, check-in {booking['checkin']}, checkout {booking['checkout']}, status {booking['status']}."

    def resume_approved(self, ctx, invoke_tool):
        if not self._proposal:
            return {"error": "There is no booking action awaiting approval."}
        proposal, self._proposal = self._proposal, None
        action = proposal.pop("action")
        if action == "register_guest":
            return self._call("register_guest", {
                "name": proposal["name"], "checkin": proposal["checkin"], "checkout": proposal["checkout"],
                "preview": False, "expected_guest_id": proposal["guest_id"], "expected_room": proposal["room"],
            }, invoke_tool)
        if action == "create_booking":
            args = {"guest_id": ctx.guest_id, "guest_name": ctx.guest_name or "Guest", "room": str(ctx.room), **proposal}
            return self._call("create_booking", args, invoke_tool)
        args = {"guest_id": ctx.guest_id, "room": str(ctx.room), "action": action, **proposal}
        return self._call("booking_action", args, invoke_tool)
