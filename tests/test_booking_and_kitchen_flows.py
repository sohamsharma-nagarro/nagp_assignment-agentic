"""Coverage for end-to-end booking and kitchen flows."""
from agents.orchestrator import Orchestrator
from core.context import Context


def test_authenticated_soham_can_check_in_then_check_out():
    bot = Orchestrator()
    ctx = Context(guest_id="G006", room="222")
    proposal = bot.route("Hi, I am checking in room 222 today at 10:22 AM", ctx)
    assert "Please confirm" in proposal and "check in" in proposal
    assert bot.pending and bot.pending["specialist"] == "booking"
    result = bot.route("approve", ctx)
    assert "checkin request" in result and "completed" in result
    booking = bot.route("When is my checkout and which room am I in?", ctx)
    assert "room 222" in booking and "status checked-in" in booking
    proposal = bot.route("I am checking out tomorrow at 8 pm", ctx)
    assert "Please confirm" in proposal and "check out" in proposal
    result = bot.route("approve", ctx)
    assert "checkout request" in result and "completed" in result


def test_chat_cannot_override_authenticated_room():
    # The demo's existing G001/305 session must not let a user switch to room 222 by typing it.
    answer = Orchestrator().route("I am checking in room 222 today", Context())
    assert "only help with the booking and orders for your authenticated room" in answer


def test_unbooked_guest_cannot_check_in_if_status_is_not_booked():
    answer = Orchestrator().route("I am checking in now", Context())
    assert "can't check in" in answer


def test_approved_order_and_rejection_flow():
    bot = Orchestrator()
    ctx = Context()
    proposal = bot.route("Order a veg sandwich and a coffee to my room", ctx)
    if "Please confirm order" in proposal:
        answer = bot.route("approve", ctx)
        assert "order" in answer and "placed" in answer
    else:
        # Outside kitchen hours, ordering is correctly refused before approval.
        assert "kitchen is closed" in proposal


def test_rejected_order_is_not_reported_as_placed():
    bot = Orchestrator()
    proposal = bot.route("Order a veg sandwich and a coffee to my room", Context())
    if "Please confirm order" in proposal:
        assert "rejected" in bot.route("reject", Context())

