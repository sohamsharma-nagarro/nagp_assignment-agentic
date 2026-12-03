"""The guest-facing orchestrator owns memory, routing, limits, and approval state."""
from __future__ import annotations
import re
from agents.booking_agent import BookingAgent
from agents.kitchen_agent import KitchenAgent
from config import APPROVAL_REQUIRED, MAX_MODEL_CALLS, MAX_TOOL_CALLS


class Orchestrator:
    def __init__(self):
        self.memory: list[dict[str, str]] = []
        self.booking, self.kitchen = BookingAgent(), KitchenAgent()
        self.pending: dict | None = None
        self._tool_counts: dict[str, int] = {}
        self.model_calls = 0

    def _invoke(self, name, agent, instruction, ctx):
        if self._tool_counts.get(name, 0) >= MAX_TOOL_CALLS:
            return f"Safety limit reached: {name} may run at most {MAX_TOOL_CALLS} times per request."
        self._tool_counts[name] = self._tool_counts.get(name, 0) + 1
        return agent.handle(instruction, ctx, invoke_tool=self._invoke_tool)

    def _invoke_tool(self, specialist, tool_name, arguments):
        key = f"{specialist}.{tool_name}"
        if self._tool_counts.get(key, 0) >= MAX_TOOL_CALLS:
            return {"error": f"Safety limit reached: {tool_name} may run at most {MAX_TOOL_CALLS} times per request."}
        self._tool_counts[key] = self._tool_counts.get(key, 0) + 1
        agent = self.booking if specialist == "booking" else self.kitchen
        return agent.call_tool(tool_name, arguments)

    @staticmethod
    def _render(result):
        if isinstance(result, dict):
            if result.get("error"):
                return result["error"]
            if result.get("status") == "confirmed":
                if result.get("action") == "register_guest":
                    return f"Welcome, {result['name']}! Check-in is confirmed. Your guest ID is {result['guest_id']}, and your assigned room is {result['room']} ({result['checkin']} to {result['checkout']})."
                if result.get("action") == "create_booking":
                    return f"Confirmed: your booking for room {result['room']} from {result['checkin']} through {result['checkout']} has been created."
                if result.get("action"):
                    return f"Confirmed: your {result['action']} request for room {result['room']} at {result['when']} has been completed."
                return f"Confirmed: your order for room {result['room']} ({', '.join(result['items'])}, total ${result['total']:.2f}) has been placed."
        return str(result)

    def route(self, msg, ctx):
        self.memory.append({"role": "user", "content": msg})
        self._tool_counts = {}
        if self.model_calls >= MAX_MODEL_CALLS:
            answer = f"Safety limit reached: no more than {MAX_MODEL_CALLS} model calls are allowed per request."
        elif self.pending:
            answer = self._resolve_pending(msg, ctx)
        elif not ctx.authenticated and not self._is_registration_input(msg):
            if re.search(r"\b(?:checkout|check\s*out|checking\s*out|check\s*[- ]?out)\b", msg, re.I):
                answer = "I can process checkout once the app has authenticated your guest. Set HOSTEL_GUEST_ID and HOSTEL_ROOM from the verified login/session; a room number in chat is not sufficient."
            else:
                answer = "To use booking or kitchen services, please start by saying you want to check in. I'll collect your name and stay dates, then assign a guest ID and an available room."
        else:
            answer = self._dispatch(msg, ctx)
        self.memory.append({"role": "assistant", "content": answer})
        return answer

    def _is_registration_input(self, msg):
        return self.booking.has_registration_draft or bool(re.search(r"\b(?:check(?:ing)?\s*[- ]?in|check me in|want to check in|trying to check in)\b", msg, re.I))

    def _resolve_pending(self, msg, ctx):
        decision = msg.strip().casefold()
        if decision in {"reject", "no", "cancel", "dont", "don't"}:
            self.pending = None
            return "Understood — the proposed action was rejected. Nothing was changed."
        if decision not in {"approve", "yes", "confirm", "approved"}:
            return "A proposed action is waiting for your decision. Reply APPROVE or REJECT."
        pending = self.pending
        if not APPROVAL_REQUIRED.get(pending["tool"], False):
            self.pending = None
            return "This action is not configured for approval and was not executed."
        result = pending["agent"].resume_approved(ctx, self._invoke_tool)
        self.pending = None
        if isinstance(result, dict) and result.get("status") == "confirmed" and result.get("action") == "register_guest":
            ctx.authenticate(result["guest_id"], result["room"], result["name"])
        return self._render(result)

    def _dispatch(self, msg, ctx):
        text = msg.casefold()
        if any(word in text for word in ("weather", "flight", "news", "movie")):
            return "I can help with booking or kitchen requests only."
        if ctx.authenticated:
            requested_rooms = re.findall(r"\broom\s*(\d{2,4})\b", text)
            if any(room != str(ctx.room) for room in requested_rooms):
                return "For privacy, I can only help with your authenticated room and cannot access or create bookings for another room."

        booking_words = ("booking", "book", "reserve", "reservation", "checkout", "check-out", "check out", "checkin", "check-in", "check in", "arrival", "stay")
        kitchen_words = ("kitchen", "menu", "food", "order", "breakfast", "lunch", "dinner", "coffee", "sandwich", "tea", "salad", "cookie", "open now")
        wants_booking = any(word in text for word in booking_words) or self.booking.has_registration_draft
        wants_kitchen = any(word in text for word in kitchen_words)
        if not wants_booking and not wants_kitchen:
            return "Would you like help with your booking or the kitchen?"

        answers = []
        if wants_booking:
            result = self._invoke("booking", self.booking, f"Complete guest request: {msg.strip()}. Use authenticated app context; assign new guests by inventory, never by room number typed in chat.", ctx)
            if isinstance(result, dict) and result.get("approval_required"):
                tool = "register_guest" if "guest ID" in result["proposal"] else ("create_booking" if "new booking" in result["proposal"].casefold() else "booking_action")
                self.pending = {"agent": self.booking, "tool": tool}
                result = result["proposal"] + " Reply APPROVE or REJECT."
            answers.append(self._render(result))
        if wants_kitchen:
            if not ctx.authenticated:
                answers.append("Please complete guest check-in before using kitchen service.")
            else:
                result = self._invoke("kitchen", self.kitchen, f"Complete guest request: {msg.strip()}. Use authenticated app context.", ctx)
                if isinstance(result, dict) and result.get("approval_required"):
                    if self.pending:
                        result = "The kitchen request also needs approval. Resolve the booking decision first."
                    else:
                        self.pending = {"agent": self.kitchen, "tool": "order_food"}
                        result = result["proposal"] + " Reply APPROVE or REJECT."
                answers.append(self._render(result))
        return "\n\n".join(answers)
