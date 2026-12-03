from agents.booking_agent import BookingAgent
from agents.kitchen_agent import KitchenAgent


def test_isolation():
    assert "order_food" not in BookingAgent.allowed
    assert "create_booking" in BookingAgent.allowed
    assert "get_booking" not in KitchenAgent.allowed


def test_direct_cross_access_is_blocked():
    import pytest
    with pytest.raises(PermissionError):
        BookingAgent().call_tool("order_food", {})
    with pytest.raises(PermissionError):
        KitchenAgent().call_tool("create_booking", {})
