"""Kitchen specialist with code-enforced MCP allow-list."""
from __future__ import annotations
import re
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

        names = [m["name"] for m in menu]
        requested = [name for name in names if re.search(r"\b" + re.escape(name.casefold()) + r"\b", text)]
        if not requested:
            return "What menu item(s) would you like? Please name one or more items from the menu."

        unknown_names = []
        # Keep only exact menu names; unknown items must not be silently substituted.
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
