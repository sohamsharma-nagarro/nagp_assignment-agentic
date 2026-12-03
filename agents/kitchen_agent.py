"""Kitchen specialist with an isolated MCP allow-list."""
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
            raise PermissionError(f"Kitchen specialist cannot access {name!r}.")
        return self.client.call(name, arguments)

    def _call(self, name, arguments, invoke_tool):
        return invoke_tool("kitchen", name, arguments) if invoke_tool else self.call_tool(name, arguments)

    def handle(self, instruction, ctx, invoke_tool=None):
        text = instruction.casefold()
        args = {"guest_id": ctx.guest_id, "room": str(ctx.room)}
        data = self._call("get_menu", args, invoke_tool)
        if data.get("error"):
            return data["error"]
        menu = data["items"]
        is_order = bool(re.search(r"\b(?:order|prepare|ready|bring|i want|can i get|could i get)\b", text))
        if not is_order:
            items = [f"{item['name']} (${item['price']:.2f}; stock {item['stock']}; allergens: {', '.join(item['allergens']) or 'none'})" for item in menu]
            return f"Kitchen is {'open' if data['open_now'] else 'closed'} now. Menu: " + "; ".join(items)

        requested_time = re.search(r"\b(?:at|around)\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", text)
        meal = next((name for name in data["hours"] if name.casefold() in text), None)
        if requested_time and meal:
            hour = int(requested_time.group(1)) % 12 + (12 if requested_time.group(3) == "pm" else 0)
            minute = int(requested_time.group(2) or 0)
            period = data["hours"][meal]
            opening = datetime.strptime(period["open"], "%H:%M").time()
            closing = datetime.strptime(period["close"], "%H:%M").time()
            if not (opening.hour * 60 + opening.minute <= hour * 60 + minute < closing.hour * 60 + closing.minute):
                return f"The kitchen is not open for {meal} at {requested_time.group(0)} (hours: {period['open']}–{period['close']}). Scheduled orders aren't supported."
        requested = [item["name"] for item in menu if re.search(r"\b" + re.escape(item["name"].casefold()) + r"\b", text)]
        if not requested:
            return "What menu item(s) would you like? Please name one or more items; I won't guess. Scheduled future orders aren't supported."
        self._proposal = {"items": requested}
        check = self._call("order_food", {**args, "items": requested, "preview": True}, invoke_tool)
        if check.get("error"):
            return check["error"]
        return {"approval_required": True, "proposal": f"Please confirm order for room {ctx.room}: {', '.join(requested)} (total ${check['total']:.2f})."}

    def resume_approved(self, ctx, invoke_tool):
        if not self._proposal:
            return {"error": "There is no kitchen order awaiting approval."}
        proposal, self._proposal = self._proposal, None
        return self._call("order_food", {"guest_id": ctx.guest_id, "room": str(ctx.room), "items": proposal["items"], "preview": False}, invoke_tool)
