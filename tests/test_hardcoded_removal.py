from agents.orchestrator import Orchestrator
from core.context import Context


def test_context_requires_authenticated_identity():
    try:
        Context().validate()
    except ValueError:
        assert True
    else:
        assert False


def test_create_booking_missing_dates():
    ctx = Context("G-TEST", "509", "Test Guest")
    answer = Orchestrator().route("Create a booking for my room", ctx)
    assert "YYYY-MM-DD" in answer


def test_create_booking_approval_and_readback():
    bot = Orchestrator()
    ctx = Context("G-NEW", "510", "Test Guest")
    proposal = bot.route("Create a booking from 2027-01-10 to 2027-01-12", ctx)
    assert "Please confirm a new booking" in proposal
    confirmation = bot.route("APPROVE", ctx)
    assert "created" in confirmation
    readback = bot.route("Show my booking", ctx)
    assert "2027-01-10" in readback and "2027-01-12" in readback


def test_rejection_does_not_create_booking():
    bot = Orchestrator()
    ctx = Context("G-REJECT", "511", "Test Guest")
    bot.route("Create a booking from 2027-02-10 to 2027-02-12", ctx)
    assert "rejected" in bot.route("REJECT", ctx)
    assert "couldn't find a booking" in bot.route("Show my booking", ctx)


def test_checkout_question_is_read_not_action():
    bot = Orchestrator()
    ctx = Context("G-CHECK", "512", "Test Guest")
    answer = bot.route("When is my checkout?", ctx)
    assert "couldn't find a booking" in answer


def test_cross_room_request_is_blocked():
    ctx = Context("G-CHECK", "512", "Test Guest")
    answer = Orchestrator().route("Show booking for room 204", ctx)
    assert "authenticated room" in answer
