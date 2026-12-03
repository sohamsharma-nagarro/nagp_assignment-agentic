"""The only guest-facing router; delegates to booking and kitchen specialists."""
from __future__ import annotations
import re
from agents.booking_agent import BookingAgent
from agents.kitchen_agent import KitchenAgent
from core.context import Context
from config import APPROVAL_REQUIRED, MAX_MODEL_CALLS, MAX_TOOL_CALLS


class Orchestrator:
    def __init__(self) -> None:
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
                if result.get("action") == "create_booking":
                    return f"Confirmed: your booking for room {result['room']} from {result['checkin']} through {result['checkout']} has been created."
                if result.get("action"):
                    return f"Confirmed: your {result['action']} request for room {result['room']} at {result['when']} has been completed."
                return f"Confirmed: your order for room {result['room']} ({', '.join(result['items'])}, total ${result['total']:.2f}) has been placed."
        return str(result)

    def route(self, msg: str, ctx: Context) -> str:
        self.memory.append({"role": "user", "content": msg})
        self._tool_counts = {}
        if self.model_calls >= MAX_MODEL_CALLS:
            answer = f"Safety limit reached: no more than {MAX_MODEL_CALLS} model calls are allowed per request."
        elif self.pending:
            answer = self._resolve_pending(msg, ctx)
        else:
            answer = self._dispatch(msg, ctx)
        self.memory.append({"role": "assistant", "content": answer})
        return answer

    def _resolve_pending(self, msg, ctx):
        decision = msg.strip().casefold()
        if decision in {"reject", "no", "cancel", "don't", "dont"}:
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

    def _dispatch(self, msg, ctx):
        text = msg.casefold()
        if any(word in text for word in ("weather", "flight", "news", "movie")):
            return "I can help with your hostel booking and kitchen. I can't help with that unrelated request."
        requested_rooms = re.findall(r"\broom\s*(\d{2,4})\b", text)
        if any(room != str(ctx.room) for room in requested_rooms):
            return "For privacy, I can only help with your authenticated room. I can't access another room's details or create a booking for a room you aren't assigned."

        booking_words = ("booking", "book", "reserve", "reservation", "checkout", "check-out", "check out", "checkin", "check in", "check-in", "arrival", "stay", "my room", "which room")
        kitchen_words = ("kitchen", "menu", "food", "order", "breakfast", "lunch", "dinner", "coffee", "sandwich", "biryani", "coke", "tea", "salad", "cookie", "open now")
        wants_booking = any(w in text for w in booking_words)
        wants_kitchen = any(w in text for w in kitchen_words)
        if "to my room" in text and not any(w in text for w in booking_words if w not in ("my room",)):
            wants_booking = False
        if not wants_booking and not wants_kitchen and len(self.memory) >= 3:
            recent = " ".join(x["content"].casefold() for x in self.memory[-4:] if x["role"] == "assistant")
            if "kitchen" in recent or "menu" in recent:
                wants_kitchen = True
            elif "booking" in recent or "checkout" in recent:
                wants_booking = True
        if not wants_booking and not wants_kitchen:
            return "Would you like help with your booking or the kitchen?"

        answers = []
        if wants_booking:
            instruction = f"Complete guest request: {msg.strip()}. Use authenticated app context; never take identity or room from chat."
            result = self._invoke("booking", self.booking, instruction, ctx)
            if isinstance(result, dict) and result.get("approval_required"):
                tool = "create_booking" if "new booking" in result["proposal"].casefold() else "booking_action"
                if APPROVAL_REQUIRED.get(tool, False):
                    self.pending = {"specialist": "booking", "agent": self.booking, "proposal": result, "tool": tool}
                    result = result["proposal"] + " Reply APPROVE or REJECT."
                else:
                    result = "This booking action is not configured for guest approval and was not executed."
            answers.append(self._render(result))
        if wants_kitchen:
            instruction = f"Complete guest request: {msg.strip()}. Use authenticated app context; never take identity or room from chat."
            result = self._invoke("kitchen", self.kitchen, instruction, ctx)
            if isinstance(result, dict) and result.get("approval_required"):
                if self.pending:
                    result = "I have the kitchen request too. Please resolve the booking decision first, then I can continue with the order."
                elif APPROVAL_REQUIRED.get("order_food", False):
                    self.pending = {"specialist": "kitchen", "agent": self.kitchen, "proposal": result, "tool": "order_food"}
                    result = result["proposal"] + " Reply APPROVE or REJECT."
            answers.append(self._render(result))
        return "\n\n".join(answers)
