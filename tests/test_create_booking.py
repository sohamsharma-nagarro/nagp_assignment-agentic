from agents.orchestrator import Orchestrator
from core.context import Context


def test_new_booking_requires_details_and_approval_then_appears_in_booking():
    bot = Orchestrator()
    ctx = Context(guest_id="NEW-GUEST-TEST", room="509", guest_name="Test Guest")
    missing = bot.route("I want to book a room", ctx)
    assert "check-in and check-out dates" in missing
    proposal = bot.route("Create a booking from 2027-01-10 to 2027-01-12", ctx)
    assert "Please confirm a new booking" in proposal
    assert bot.pending and bot.pending["tool"] == "create_booking"
    assert "booking for room 509" in bot.route("APPROVE", ctx)
    readback = bot.route("Show my booking", ctx)
    assert "Test Guest" in readback and "2027-01-10" in readback


def test_booking_date_range_validation():
    bot = Orchestrator()
    ctx = Context(guest_id="DATE-TEST", room="510")
    answer = bot.route("Book a room from 2027-03-12 to 2027-03-10", ctx)
    assert "check-out date must be after" in answer


def test_booking_creation_rejection_does_not_create_record():
    bot = Orchestrator()
    ctx = Context(guest_id="REJECT-TEST", room="511")
    bot.route("Reserve a room from 2027-04-10 to 2027-04-12", ctx)
    assert "rejected" in bot.route("REJECT", ctx)
    answer = bot.route("Show my booking", ctx)
    assert "couldn't find a booking" in answer
