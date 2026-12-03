from agents.orchestrator import Orchestrator
from core.context import Context


def test_checkout_request_with_date_and_time_requires_approval():
    bot = Orchestrator()
    ctx = Context(guest_id="G001", room="305", guest_name="Test Guest")
    proposal = bot.route("I will be check out on 05-12-2026 around 6:00 AM", ctx)
    assert "Please confirm" in proposal
    assert "checkout" in proposal
    assert "05-12-2026" in proposal and "6:00 AM" in proposal
    result = bot.route("APPROVE", ctx)
    assert "checkout request" in result and "completed" in result


def test_checkout_question_does_not_execute_action():
    bot = Orchestrator()
    ctx = Context(guest_id="G001", room="305", guest_name="Test Guest")
    result = bot.route("My check-out date will be 2026-12-05 at 6 AM", ctx)
    assert "Booking for" in result
    assert bot.pending is None


def test_unauthenticated_checkout_gets_auth_guidance_not_registration_loop():
    result = Orchestrator().route("I will be check out on 05-12-2026 around 6:00 AM", Context())
    assert "authenticated your guest" in result
    assert "HOSTEL_GUEST_ID" in result
