"""Kitchen specialist; only kitchen MCP tools are exposed to this agent."""
from __future__ import annotations
import re
from core.context import Context
from mcp_server.client import MCPToolClient


class KitchenAgent:
    allowed = frozenset({"get_menu", "order_food"})
    system_prompt = "Handle only menu and food orders for the authenticated guest's room."

    def __init__(self):
        self.client = MCPToolClient("kitchen", self.allowed)
        self._proposal: dict | None = None

    def reset_request(self):
        pass

    def call_tool(self, name, arguments):
        if name not in self.allowed:
            raise PermissionError(f"Kitchen specialist is not allowed to use {name}.")
        return self.client.call(name, arguments)

    def handle(self, instruction, ctx, invoke_tool=None):
        text = instruction.lower()
        menu_data = self.call_tool("get_menu", {"guest_id": ctx.guest_id, "room": ctx.room})
        if isinstance(menu_data, dict) and menu_data.get("error"):
            return menu_data["error"]
        is_order = any(word in text for word in ("order", "ready", "prepare", "bring"))
        if not is_order:
            lines = [f"{m['name']} (${m['price']:.2f}; stock {m['stock']}; allergens: {', '.join(m['allergens']) or 'none'})" for m in menu_data["items"]]
            return f"Kitchen is {'open' if menu_data['open_now'] else 'closed'} now. Menu: " + "; ".join(lines)
        names = [m["name"] for m in menu_data["items"]]
        requested = [name for name in names if re.search(r"\b" + re.escape(name.lower()) + r"\b", text)]
        if not requested:
            return "What would you like to order? Please name one or more menu items; I won't guess."
        self._proposal = {"items": requested}
        # Validate closed/stock before asking for approval; the server repeats these checks on execution.
        check = self.call_tool("order_food", {"guest_id": ctx.guest_id, "room": ctx.room, "items": requested, "preview": True})
        if isinstance(check, dict) and check.get("error"):
            return check["error"]
        return {"approval_required": True, "proposal": f"Please confirm order for room {ctx.room}: {', '.join(requested)} (total ${check['total']:.2f}). Reply APPROVE or REJECT."}

    def resume_approved(self, result, ctx, invoke_tool):
        if not self._proposal:
            return "There is no kitchen order awaiting approval."
        p = self._proposal
        self._proposal = None
        return self.call_tool("order_food", {"guest_id": ctx.guest_id, "room": ctx.room, "items": p["items"], "preview": False})
