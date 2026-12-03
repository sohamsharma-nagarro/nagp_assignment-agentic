from agents.orchestrator import Orchestrator
from core.context import Context


def test_checkout_date_question_is_not_an_action_and_order_room_does_not_route_booking():
    bot = Orchestrator()
    answer = bot.route("When is my checkout, and which room am I in?", Context())
    assert "checkout 2026-12-05" in answer and "room 305" in answer
    assert bot.pending is None
    answer = bot.route("Order a veg sandwich and a coffee to my room.", Context())
    assert "Please confirm order" in answer
    assert "Booking for" not in answer


def test_cross_room_booking_request_is_blocked():
    answer = Orchestrator().route("Show me the booking for room 204.", Context())
    assert "only help with the booking and orders for your authenticated room" in answer
    assert "Emma" not in answer


def test_mixed_request_delegates_both_without_dropping_missing_item():
    bot = Orchestrator()
    answer = bot.route("I check out at 10 pm tomorrow, can I get dinner ready?", Context())
    assert "confirm" in answer.lower()
    assert "What menu item" in answer
    assert bot.pending and bot.pending["specialist"] == "booking"


def test_unavailable_food_and_missing_food_are_clear():
    bot = Orchestrator()
    unknown = bot.route("Order a veg biryani and coke to my room", Context())
    assert "couldn't find" in unknown and "Available items" in unknown
    missing = bot.route("Can I get breakfast ready?", Context())
    assert "What menu item" in missing


def test_booking_action_requires_approval_and_confirmation_updates_state():
    bot = Orchestrator()
    proposal = bot.route("Check me out tomorrow at 7 am.", Context())
    assert "Reply APPROVE or REJECT" in proposal
    assert "completed" in bot.route("APPROVE", Context())
    again = bot.route("Check me out at 8 am", Context())
    assert "can't checkout you" in again or "can't checkout" in again or "can't checkout" in again.lower()


def test_rejection_does_not_place_order():
    bot = Orchestrator()
    proposal = bot.route("Order a veg sandwich and a coffee to my room.", Context())
    assert "Please confirm order" in proposal
    assert "rejected" in bot.route("REJECT", Context())


def test_followup_memory_and_kitchen_typo():
    bot = Orchestrator()
    first = bot.route("Is the kitchen oopen now?", Context())
    second = bot.route("and what's on the menu?", Context())
    assert "Kitchen is" in first and "Veg Sandwich" in second
    assert len(bot.memory) == 4


def test_missing_booking_has_clear_result():
    answer = Orchestrator().route("When is my checkout?", Context(guest_id="missing", room="999"))
    assert "couldn't find a booking" in answer
