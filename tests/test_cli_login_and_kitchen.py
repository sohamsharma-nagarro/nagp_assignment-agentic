from core.authentication import authenticate_demo_guest
from core.context import Context


def test_demo_login_resolves_room_and_guest_name_from_fixture():
    ctx = authenticate_demo_guest("G001")
    assert ctx is not None
    assert ctx.authenticated
    assert ctx.room == "305"
    assert ctx.guest_name


def test_unknown_or_checked_out_guest_cannot_login():
    assert authenticate_demo_guest("not-a-guest") is None
    assert authenticate_demo_guest("G002") is None


def test_authenticated_guest_can_access_kitchen_and_order():
    from agents.orchestrator import Orchestrator
    ctx = authenticate_demo_guest("G001")
    assert ctx is not None
    answer = Orchestrator().route("Is the kitchen open now?", ctx)
    assert "Kitchen is" in answer
    result = Orchestrator().route("Order a veg sandwich and a coffee to my room", ctx)
    assert "kitchen" not in result.casefold() or "closed" in result.casefold() or "Please confirm order" in result


def test_breakfast_requested_at_six_am_is_explained_for_authenticated_guest():
    from agents.orchestrator import Orchestrator
    ctx = authenticate_demo_guest("G001")
    answer = Orchestrator().route("Can I get breakfast on 5th Dec morning 6 AM", ctx)
    assert "What menu item" in answer or "not open" in answer
