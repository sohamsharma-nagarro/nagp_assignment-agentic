"""Guest-facing router. Specialists receive only complete, standalone instructions."""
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
        self.model_calls = 0  # Deterministic demo: no external model is configured.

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
        action_tool = "booking_action" if pending["specialist"] == "booking" else "order_food"
        if not APPROVAL_REQUIRED.get(action_tool, False):
            self.pending = None
            return "This action is not configured for guest approval and was not executed."
        result = pending["agent"].resume_approved(ctx, self._invoke_tool)
        self.pending = None
        return self._render(result)

    def _dispatch(self, msg, ctx):
        text = msg.casefold()
        if any(word in text for word in ("weather", "flight", "news", "movie")):
            return "I can help with your hostel booking and kitchen. I can't help with that unrelated request."

        # Any room number supplied in chat is untrusted. Never look up or reveal another guest.
        requested_rooms = re.findall(r"\broom\s*(\d{2,4})\b", text)
        if any(room != str(ctx.room) for room in requested_rooms):
            return "For privacy, I can only help with the booking and orders for your authenticated room. I can't access another room's details."

        booking_words = ("booking", "checkout", "check-out", "check out", "checkin", "check-in", "check in", "arrival", "stay", "my room", "which room")
        kitchen_words = ("kitchen", "menu", "food", "order", "breakfast", "lunch", "dinner", "coffee", "sandwich", "biryani", "coke", "tea", "salad", "cookie", "open now")
        wants_booking = any(w in text for w in booking_words)
        wants_kitchen = any(w in text for w in kitchen_words)

        # “room” on its own (e.g. “deliver to my room”) is not booking intent.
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
        # Do not treat a checkout date question as a request to check out.
        if wants_booking:
            instruction = f"Complete guest request: {msg.strip()}. Answer only for the authenticated guest provided in context."
            result = self._invoke("booking", self.booking, instruction, ctx)
            if isinstance(result, dict) and result.get("approval_required"):
                if not APPROVAL_REQUIRED.get("booking_action", False):
                    answers.append("Booking actions are not currently enabled for approval, so I can't perform that action.")
                else:
                    self.pending = {"specialist": "booking", "agent": self.booking, "proposal": result}
                    answers.append(result["proposal"] + " Reply APPROVE or REJECT.")
            else:
                answers.append(self._render(result))
        if wants_kitchen:
            instruction = f"Complete guest request: {msg.strip()}. Use the authenticated guest and room provided in context; do not infer identity from chat."
            result = self._invoke("kitchen", self.kitchen, instruction, ctx)
            if isinstance(result, dict) and result.get("approval_required"):
                if not APPROVAL_REQUIRED.get("order_food", False):
                    answers.append("Orders are not currently enabled for approval, so I can't place that order.")
                elif self.pending:
                    answers.append("I have the kitchen request too. Please resolve the booking decision first, then I can continue with the order.")
                else:
                    self.pending = {"specialist": "kitchen", "agent": self.kitchen, "proposal": result}
                    answers.append(result["proposal"] + " Reply APPROVE or REJECT.")
            else:
                answers.append(self._render(result))
        return "\n\n".join(answers)
