"""Kitchen specialist; MCP access is restricted to kitchen tools."""
from __future__ import annotations
import re
from difflib import SequenceMatcher
from mcp_server.client import MCPToolClient


class KitchenAgent:
    allowed = frozenset({"get_menu", "order_food"})
    system_prompt = "Handle only menu and food orders for the authenticated guest's room."

    def __init__(self):
        self.client = MCPToolClient("kitchen", self.allowed)
        self._proposal = None

    def call_tool(self, name, arguments):
        if name not in self.allowed:
            raise PermissionError(f"Kitchen specialist is not allowed to use {name}.")
        return self.client.call(name, arguments)

    def _call(self, name, args, invoke_tool):
        return invoke_tool("kitchen", name, args) if invoke_tool else self.call_tool(name, args)

    @staticmethod
    def _requested_items(text, menu):
        names = [item["name"] for item in menu]
        # Capture the requested phrase rather than silently dropping unsupported items.
        match = re.search(r"\b(?:order|want|like|get)\b\s+(.+?)(?:\s+to my room|\s+to room\s+\d+|$)", text, re.I)
        if not match:
            return [], []
        phrase = re.sub(r"^(?:me\s+)?", "", match.group(1).strip(), flags=re.I)
        parts = re.split(r"\s*(?:,|\band\b|\bwith\b)\s*", phrase, flags=re.I)
        selected, unknown = [], []
        for part in parts:
            part = re.sub(r"^(?:a|an|the|some)\s+", "", part.strip(), flags=re.I)
            part = re.sub(r"\s+(?:please|for me)$", "", part, flags=re.I).strip(" .?!")
            if not part:
                continue
            exact = next((name for name in names if name.casefold() == part.casefold()), None)
            close = max(names, key=lambda n: SequenceMatcher(None, part.casefold(), n.casefold()).ratio())
            if exact:
                selected.append(exact)
            elif SequenceMatcher(None, part.casefold(), close.casefold()).ratio() >= 0.82:
                selected.append(close)
            else:
                unknown.append(part)
        return selected, unknown

    def handle(self, instruction, ctx, invoke_tool=None):
        text = instruction.casefold()
        args = {"guest_id": ctx.guest_id, "room": str(ctx.room)}
        data = self._call("get_menu", args, invoke_tool)
        if isinstance(data, dict) and data.get("error"):
            return data["error"]
        menu = data["items"]
        meal_request = any(w in text for w in ("breakfast", "lunch", "dinner"))
        order_intent = any(w in text for w in ("order", "ready", "prepare", "bring", "can i get", "could i get", "i want")) or (meal_request and bool(re.search(r"\b(?:at|ready|get|order)\b", text)))
        if not order_intent:
            lines = [f"{m['name']} (${m['price']:.2f}; stock {m['stock']}; allergens: {', '.join(m['allergens']) or 'none'})" for m in menu]
            return f"Kitchen is {'open' if data['open_now'] else 'closed'} now. Opening hours: {data['hours']}. Menu: " + "; ".join(lines)
        requested, unknown = self._requested_items(text, menu)
        if unknown:
            available = ", ".join(names["name"] for names in menu)
            return f"I couldn't find {', '.join(repr(x) for x in unknown)} on the menu. Available items are: {available}. What would you like instead?"
        if not requested:
            return "What menu item(s) would you like for that meal? Please name the food; I won't guess."
        self._proposal = {"items": requested}
        check = self._call("order_food", {**args, "items": requested, "preview": True}, invoke_tool)
        if isinstance(check, dict) and check.get("error"):
            return check["error"]
        return {"approval_required": True, "proposal": f"Please confirm order for room {ctx.room}: {', '.join(requested)} (total ${check['total']:.2f})."}

    def resume_approved(self, ctx, invoke_tool):
        if not self._proposal:
            return {"error": "There is no kitchen order awaiting approval."}
        proposal, self._proposal = self._proposal, None
        args = {"guest_id": ctx.guest_id, "room": str(ctx.room), "items": proposal["items"], "preview": False}
        return self._call("order_food", args, invoke_tool)
