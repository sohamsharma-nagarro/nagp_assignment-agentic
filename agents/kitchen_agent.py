"""Kitchen specialist: menu and orders are available only in the authenticated session."""
from __future__ import annotations
import re
from datetime import datetime
from mcp_server.client import MCPToolClient


class KitchenAgent:
    allowed = frozenset({"get_menu", "order_food"})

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
        requested = [name for name in names if re.search(r"\b" + re.escape(name.casefold()) + r"\b", text)]
        return requested

    def handle(self, instruction, ctx, invoke_tool=None):
        text = instruction.casefold()
        args = {"guest_id": ctx.guest_id, "room": str(ctx.room)}
        data = self._call("get_menu", args, invoke_tool)
        if isinstance(data, dict) and data.get("error"):
            return data["error"]
        menu = data["items"]
        is_order = bool(re.search(r"\b(?:order|prepare|ready|bring|i want|can i get|could i get)\b", text))
        if not is_order:
            lines = [f"{m['name']} (${m['price']:.2f}; stock {m['stock']}; allergens: {', '.join(m['allergens']) or 'none'})" for m in menu]
            return f"Kitchen is {'open' if data['open_now'] else 'closed'} now. Menu: " + "; ".join(lines)

        requested_time = re.search(r"\b(?:at|around)\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", text)
        if requested_time:
            hour = int(requested_time.group(1)) % 12
            if requested_time.group(3) == "pm":
                hour += 12
            minute = int(requested_time.group(2) or 0)
            requested_clock = (hour, minute)
            for meal, period in data["hours"].items():
                opens = datetime.strptime(period["open"], "%H:%M").time()
                closes = datetime.strptime(period["close"], "%H:%M").time()
                if meal.casefold() in text and not ((opens.hour, opens.minute) <= requested_clock < (closes.hour, closes.minute)):
                    return f"The kitchen is not open for {meal} at {requested_time.group(0)} (hours: {period['open']}–{period['close']}). Scheduled future orders aren't supported yet. Would you like to order during kitchen hours?"

        requested = self._requested_items(text, menu)
        if not requested:
            if any(meal in text for meal in data["hours"]):
                return "What menu item(s) would you like for that meal? I can place orders during kitchen hours, but future scheduled orders aren't supported yet."
            return "What menu item(s) would you like? Please name one or more items from the menu."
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
