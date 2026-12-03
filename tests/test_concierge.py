from agents.orchestrator import Orchestrator
from core.context import Context


def test_booking_action_waits_for_approval_then_confirms():
    bot = Orchestrator()
    proposal = bot.route("Check me out tomorrow at 7 am.", Context())
    assert "Reply APPROVE or REJECT" in proposal
    assert bot.pending
    answer = bot.route("APPROVE", Context())
    assert "confirmed" in answer
    assert bot.pending is None


def test_order_waits_for_approval_and_rejection_does_not_place_it():
    bot = Orchestrator()
    proposal = bot.route("Order a veg sandwich and a coffee to my room.", Context())
    assert "Veg Sandwich" in proposal and "Coffee" in proposal
    assert "Reply APPROVE" in proposal
    answer = bot.route("REJECT", Context())
    assert "rejected" in answer
    assert "confirmed" not in answer


def test_missing_order_detail_and_out_of_scope():
    bot = Orchestrator()
    assert "What would you like to order" in bot.route("Can I get breakfast ready?", Context())
    assert "unrelated" in bot.route("What's the weather today?", Context())


def test_other_room_is_not_disclosed():
    answer = Orchestrator().route("Show me the booking for room 204.", Context())
    assert "couldn't find" in answer
    assert "Emma" not in answer


def test_memory_and_followup():
    bot = Orchestrator()
    first = bot.route("Is the kitchen open now?", Context())
    second = bot.route("and what's on the menu?", Context())
    assert "Kitchen is" in first
    assert "Veg Sandwich" in second
    assert len(bot.memory) == 4


def test_missing_booking_has_clear_result(monkeypatch):
    answer = Orchestrator().route("When is my checkout?", Context(guest_id="missing", room="999"))
    assert "couldn't find a booking" in answer
