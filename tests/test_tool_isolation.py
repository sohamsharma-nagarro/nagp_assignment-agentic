"""Per-specialist MCP discovery and invocation allow-lists."""
import pytest
from agents.booking_agent import BookingAgent
from agents.kitchen_agent import KitchenAgent


def test_specialists_only_discover_their_own_mcp_tools():
    booking, kitchen = BookingAgent(), KitchenAgent()
    assert {t.name for t in booking.client.list_tools()} == BookingAgent.allowed
    assert {t.name for t in kitchen.client.list_tools()} == KitchenAgent.allowed
    assert "order_food" not in {t.name for t in booking.client.list_tools()}
    assert "get_booking" not in {t.name for t in kitchen.client.list_tools()}


def test_allowlist_is_enforced_even_for_direct_calls():
    with pytest.raises(PermissionError):
        BookingAgent().call_tool("order_food", {})
    with pytest.raises(PermissionError):
        KitchenAgent().call_tool("get_booking", {})
