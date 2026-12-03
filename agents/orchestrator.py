"""Only the orchestrator talks to guests; delegates complete instructions to specialists."""
from __future__ import annotations
import re
from config import APPROVAL_REQUIRED, MAX_MODEL_CALLS, MAX_TOOL_CALLS
from agents.booking_agent import BookingAgent
from agents.kitchen_agent import KitchenAgent


class Orchestrator:
    def __init__(self):
        self.memory: list[dict[str, str]] = []
        self.booking, self.kitchen = BookingAgent(), KitchenAgent()
        self.pending = None
        self._tool_counts: dict[str, int] = {}
        self.model_calls = 0  # Deterministic implementation: no model calls are made.

    def _invoke(self, name, specialist, instruction, ctx):
        key = f"specialist:{name}"
        if self._tool_counts.get(key, 0) >= MAX_TOOL_CALLS:
            return {"error": f"Safety limit reached: specialist {name} may run at most {MAX_TOOL_CALLS} times per request."}
        self._tool_counts[key] = self._tool_counts.get(key, 0) + 1
        return specialist.handle(instruction, ctx, invoke_tool=self._invoke_tool)

    def _invoke_tool(self, specialist_name, tool_name, arguments):
        key = f"tool:{tool_name}"
        if self._tool_counts.get(key, 0) >= MAX_TOOL_CALLS:
            return {"error": f"Safety limit reached: tool {tool_name} may run at most {MAX_TOOL_CALLS} times per request."}
        self._tool_counts[key] = self._tool_counts.get(key, 0) + 1
        specialist = self.booking if specialist_name == "booking" else self.kitchen
        try:
            return specialist.call_tool(tool_name, arguments)
        except Exception as exc:
            return {"error": f"The {tool_name} service failed safely: {exc}"}

    @staticmethod
    def _render(result):
        if isinstance(result, dict):
            if result.get("error"):
                return result["error"]
            if result.get("status") == "confirmed":
                if result.get("action") == "checkout":
                    return f"Confirmed: checkout from room {result['room']} at {result['when']} is complete."
                if result.get("action") == "checkin":
                    return f"Confirmed: check-in to room {result['room']} at {result['when']} is complete."
                if "items" in result:
                    return f"Confirmed: order for room {result['room']} ({', '.join(result['items'])}, total ${result['total']:.2f}) has been placed."
        return str(result)

    def route(self, message: str, ctx) -> str:
        self.memory.append({"role": "user", "content": message})
        self._tool_counts = {}
        if self.model_calls >= MAX_MODEL_CALLS:
            answer = f"Safety limit reached: model calls are capped at {MAX_MODEL_CALLS} per request."
        elif not ctx or not ctx.authenticated:
            answer = "Please sign in with an active guest account before requesting booking or kitchen service."
        elif self.pending:
            answer = self._resolve_pending(message, ctx)
        else:
            answer = self._dispatch(message, ctx)
        self.memory.append({"role": "assistant", "content": answer})
        return answer

    def _resolve_pending(self, message, ctx):
        decision = message.strip().casefold()
        if decision in {"reject", "no", "cancel"}:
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
        return self._render(result)

    def _dispatch(self, message, ctx):
        text = message.casefold()
        if re.search(r"\b(?:weather|flight|news|movie)\b", text):
            return "I can help with your hostel booking and kitchen only; I can't help with that unrelated request."
        rooms = re.findall(r"\broom\s+(\d+)\b", text)
        if any(room != str(ctx.room).casefold() for room in rooms):
            return "For privacy, I can only help with the booking and orders for your authenticated room."
        booking_terms = ("booking", "checkout", "check-out", "check out", "check me out", "checking out", "checkin", "check-in", "check in", "room", "arrival", "stay")
        kitchen_terms = ("kitchen", "menu", "food", "order", "breakfast", "lunch", "dinner", "coffee", "sandwich", "tea", "salad", "cookie", "open now")
        wants_booking = any(term in text for term in booking_terms)
        wants_kitchen = any(term in text for term in kitchen_terms)
        if not wants_booking and not wants_kitchen:
            previous = " ".join(entry["content"].casefold() for entry in self.memory[-4:] if entry["role"] == "assistant")
            if "kitchen" in previous or "menu" in previous:
                wants_kitchen = True
        if not wants_booking and not wants_kitchen:
            return "Would you like help with your booking or the kitchen?"

        replies = []
        if wants_booking:
            instruction = f"Handle this complete request using only authenticated guest context: {message.strip()}"
            result = self._invoke("booking", self.booking, instruction, ctx)
            if isinstance(result, dict) and result.get("approval_required"):
                self.pending = {"agent": self.booking, "tool": "booking_action"}
                result = result["proposal"] + " Reply APPROVE or REJECT."
            replies.append(self._render(result))
        if wants_kitchen:
            instruction = f"Handle this complete request using only authenticated guest context: {message.strip()}"
            result = self._invoke("kitchen", self.kitchen, instruction, ctx)
            if isinstance(result, dict) and result.get("approval_required"):
                if self.pending:
                    result = "The kitchen request also needs approval; resolve the booking decision first."
                else:
                    self.pending = {"agent": self.kitchen, "tool": "order_food"}
                    result = result["proposal"] + " Reply APPROVE or REJECT."
            replies.append(self._render(result))
        return "\n\n".join(replies)
