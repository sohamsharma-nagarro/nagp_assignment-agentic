"""Tests for unauthenticated guest registration and allocation."""
from agents.orchestrator import Orchestrator
from core.context import Context


def test_new_guest_is_registered_from_chat_with_server_assigned_id_and_room():
    bot = Orchestrator()
    ctx = Context()
    first = bot.route("Hi, I want to check in. My name is Ada Lovelace", ctx)
    assert "check-in and check-out dates" in first
    proposal = bot.route("2027-01-10 to 2027-01-12", ctx)
    assert "Please confirm check-in" in proposal
    assert "guest ID G007" in proposal
    assert "available room" in proposal
    assert "222" not in proposal  # A room number from chat is never used for allocation.
    result = bot.route("APPROVE", ctx)
    assert "Welcome, Ada Lovelace" in result
    assert ctx.authenticated
    assert ctx.guest_id == "G007"
    assert ctx.room != ""
    assert bot.route("Show my booking", ctx).find(ctx.room) >= 0


def test_guest_cannot_select_room_by_typing_it():
    bot = Orchestrator()
    ctx = Context()
    bot.route("I am checking in. My name is Sam Guest", ctx)
    proposal = bot.route("2027-01-10 to 2027-01-12; assign me room 222", ctx)
    assert "available room" in proposal
    assert "room 222" not in proposal


def test_registration_requires_explicit_approval():
    bot = Orchestrator()
    ctx = Context()
    bot.route("I want to check in. My name is Guest Test", ctx)
    bot.route("2027-01-10 to 2027-01-12", ctx)
    assert not ctx.authenticated
    assert "rejected" in bot.route("REJECT", ctx)
    assert not ctx.authenticated


def test_non_registration_actions_require_identity():
    answer = Orchestrator().route("Show me the menu", Context())
    assert "start by saying you want to check in" in answer
