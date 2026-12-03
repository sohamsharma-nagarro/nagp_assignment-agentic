"""Deterministic, session-scoped orchestrator for the Sunrise Hostel demo."""
from __future__ import annotations

from agents.booking_agent import BookingAgent
from agents.kitchen_agent import KitchenAgent
from core.context import Context
from config import MAX_MODEL_CALLS, MAX_TOOL_CALLS


class Orchestrator:
    """The only guest-facing agent; it owns history, routing, and approvals."""

    def __init__(self) -> None:
        self.memory: list[dict[str, str]] = []
        self.booking = BookingAgent()
        self.kitchen = KitchenAgent()
        self.pending: dict | None = None
        self._tool_counts: dict[str, int] = {}
        self.model_calls = 0  # This no-API-key demo uses deterministic agents (zero model calls).
        self._turn = 0

    def _invoke(self, name: str, agent, instruction: str, ctx: Context) -> str:
        if self._tool_counts.get(name, 0) >= MAX_TOOL_CALLS:
            return f"Safety limit reached: {name} may run at most {MAX_TOOL_CALLS} times per request."
        self._tool_counts[name] = self._tool_counts.get(name, 0) + 1
        return agent.handle(instruction, ctx, invoke_tool=self._invoke_tool)

    def _invoke_tool(self, name: str, specialist, tool_name: str, arguments: dict) -> str:
        key = f"{specialist}.{tool_name}"
        if self._tool_counts.get(key, 0) >= MAX_TOOL_CALLS:
            return f"Safety limit reached: {tool_name} may run at most {MAX_TOOL_CALLS} times per request."
        self._tool_counts[key] = self._tool_counts.get(key, 0) + 1
        agent = self.booking if specialist == "booking" else self.kitchen
        return agent.call_tool(tool_name, arguments)

    def route(self, msg: str, ctx: Context) -> str:
        self.memory.append({"role": "user", "content": msg})
        self._turn += 1
        self._tool_counts = {}
        self.booking.reset_request()
        self.kitchen.reset_request()
        if self.model_calls >= MAX_MODEL_CALLS:
            answer = f"Safety limit reached: no more than {MAX_MODEL_CALLS} model calls are allowed per request."
        elif self.pending:
            answer = self._resolve_pending(msg, ctx)
        else:
            answer = self._dispatch(msg, ctx)
        self.memory.append({"role": "assistant", "content": answer})
        return answer

    def _resolve_pending(self, msg: str, ctx: Context) -> str:
        decision = msg.strip().lower()
        if decision in {"reject", "no", "cancel", "don't"}:
            self.pending = None
            return "Understood — the proposed action was rejected. Nothing was changed."
        if decision not in {"approve", "yes", "confirm", "approved"}:
            return "A proposed action is waiting for your decision. Reply APPROVE or REJECT."
        pending = self.pending
        # Keep it pending until the specialist confirms completion; approval alone is not success.
        result = self._invoke(pending["specialist"], pending["agent"], pending["instruction"], ctx)
        if isinstance(result, dict) and result.get("approval_required"):
            result = pending["agent"].resume_approved(result, ctx, self._invoke_tool)
        if isinstance(result, dict) and result.get("approval_required"):
            return f"{result['proposal']}\nReply APPROVE or REJECT."
        self.pending = None
        return str(result)

    def _dispatch(self, msg: str, ctx: Context) -> str:
        text = msg.lower()
        if any(word in text for word in ("weather", "flight", "news", "movie")):
            return "I can help with your hostel booking and kitchen. I can't help with that unrelated request."
        booking_words = ("booking", "room", "checkout", "check out", "check-out", "checkin", "check in", "check-in", "stay", "arrival")
        kitchen_words = ("kitchen", "menu", "food", "order", "breakfast", "lunch", "dinner", "coffee", "sandwich", "open now")
        wants_booking = any(w in text for w in booking_words)
        wants_kitchen = any(w in text for w in kitchen_words)
        # Follow-up references inherit the previous topic without handing history to specialists.
        if not wants_booking and not wants_kitchen and self.memory[:-1]:
            previous = " ".join(x["content"].lower() for x in self.memory[-4:] if x["role"] == "assistant")
            if "kitchen" in previous or "menu" in previous:
                wants_kitchen = True
            elif "booking" in previous or "room" in previous:
                wants_booking = True
        if not wants_booking and not wants_kitchen:
            return "Would you like help with your booking or the kitchen?"
        outputs = []
        if wants_booking:
            # Complete, self-contained instructions: specialists have no access to this chat.
            instruction = f"Guest asks: {msg.strip()}. Use only the authenticated guest context."
            result = self._invoke("booking", self.booking, instruction, ctx)
            if isinstance(result, dict) and result.get("approval_required"):
                self.pending = {"specialist": "booking", "agent": self.booking, "instruction": instruction, "proposal": result["proposal"]}
                result = f"{result['proposal']}\nReply APPROVE or REJECT."
            outputs.append(str(result))
        if wants_kitchen:
            instruction = f"Guest asks: {msg.strip()}. Use only the authenticated guest context."
            result = self._invoke("kitchen", self.kitchen, instruction, ctx)
            if isinstance(result, dict) and result.get("approval_required"):
                if self.pending:
                    # Do not silently drop either approval: make the guest resolve one action at a time.
                    result = "The kitchen action also needs approval; I will present it after the booking decision."
                else:
                    self.pending = {"specialist": "kitchen", "agent": self.kitchen, "instruction": instruction, "proposal": result["proposal"]}
                    result = f"{result['proposal']}\nReply APPROVE or REJECT."
            outputs.append(str(result))
        return "\n\n".join(outputs)
