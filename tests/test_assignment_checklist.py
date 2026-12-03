"""Checklist-oriented tests: MCP isolation, approval, memory, identity, and admin access."""
from agents.booking_agent import BookingAgent
from agents.kitchen_agent import KitchenAgent
from agents.orchestrator import Orchestrator
from core.context import Context


def test_specialists_discover_only_own_mcp_tools():
    booking, kitchen = BookingAgent(), KitchenAgent()
    assert {tool.name for tool in booking.client.list_tools()} == BookingAgent.allowed
    assert {tool.name for tool in kitchen.client.list_tools()} == KitchenAgent.allowed
    assert "get_booking" not in {tool.name for tool in kitchen.client.list_tools()}
    assert "get_menu" not in {tool.name for tool in booking.client.list_tools()}


def test_booking_question_is_read_only():
    result = Orchestrator().route("When is my checkout, and which room am I in?", Context("G001", "305"))
    assert "checkout" in result and "room 305" in result


def test_checkout_waits_for_approval_then_reports_confirmed():
    bot, ctx = Orchestrator(), Context("G001", "305")
    proposal = bot.route("Check me out tomorrow at 7 am", ctx)
    assert "Reply APPROVE or REJECT" in proposal and bot.pending
    answer = bot.route("APPROVE", ctx)
    assert "checkout" in answer and "complete" in answer


def test_order_waits_for_approval():
    bot, ctx = Orchestrator(), Context("G001", "305")
    proposal = bot.route("Order a veg sandwich and a coffee to my room", ctx)
    assert "Please confirm order" in proposal or "kitchen is closed" in proposal
    if bot.pending:
        assert "placed" in bot.route("APPROVE", ctx)


def test_kitchen_menu_followup_and_memory():
    bot, ctx = Orchestrator(), Context("G001", "305")
    first = bot.route("Is the kitchen open now?", ctx)
    second = bot.route("and what's on the menu?", ctx)
    assert "Kitchen is" in first and "Menu:" in second
    assert len(bot.memory) == 4


def test_cross_room_is_blocked_and_weather_declined():
    bot, ctx = Orchestrator(), Context("G001", "305")
    assert "authenticated room" in bot.route("Show me the booking for room 204", ctx)
    assert "unrelated" in bot.route("What's the weather today?", ctx)


def test_unauthenticated_guest_cannot_use_concierge():
    answer = Orchestrator().route("Is the kitchen open now?", Context("", ""))
    assert "sign in" in answer


def test_admin_add_guest_tool_not_in_specialist_allowlists():
    assert "admin_add_guest" not in BookingAgent.allowed
    assert "admin_add_guest" not in KitchenAgent.allowed
