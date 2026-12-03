"""CLI with mock-guest sign-in for the fictional demo."""
import os
from agents.orchestrator import Orchestrator
from core.authentication import authenticate_demo_guest
from core.context import Context


def _get_session():
    guest_id = os.getenv("HOSTEL_GUEST_ID", "").strip()
    if guest_id:
        context = authenticate_demo_guest(guest_id)
        if context:
            return context
        raise SystemExit("No active mock booking found for HOSTEL_GUEST_ID. Check data/bookings.json or start a new guest registration.")

    print("Demo sign-in: enter a guest ID from data/bookings.json, or press Enter to register a new guest.")
    guest_id = input("Guest ID: ").strip()
    if not guest_id:
        return Context()
    context = authenticate_demo_guest(guest_id)
    if not context:
        print("No active mock booking found for that guest ID. You can start a new registration instead.")
        return Context()
    return context


def main():
    ctx = _get_session()
    bot = Orchestrator()
    if ctx.authenticated:
        print(f"Signed in as {ctx.guest_name} (guest {ctx.guest_id}, room {ctx.room}). Type 'quit' to leave.")
    else:
        print("Sunrise Hostel registration. Say 'I want to check in' to register a new guest.")
    while True:
        try:
            message = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if message.casefold() in {"quit", "exit"}:
            break
        print("Concierge:", bot.route(message, ctx))
        if ctx.authenticated:
            print(f"[Signed in as {ctx.guest_name}, guest {ctx.guest_id}, room {ctx.room}]")

if __name__ == "__main__":
    main()
