"""CLI guest session; identity is resolved from the mock fixture, not chat."""
import os
from agents.orchestrator import Orchestrator
from core.authentication import authenticate_demo_guest


def main():
    guest_id = os.getenv("HOSTEL_GUEST_ID", "").strip()
    if not guest_id:
        guest_id = input("Demo guest ID from data/bookings.json: ").strip()
    ctx = authenticate_demo_guest(guest_id) if guest_id else None
    if ctx is None:
        raise SystemExit("No active mock booking was found. Guest registration must be performed by an authorized admin using `python -m core.guest_admin`.")
    bot = Orchestrator()
    print(f"Signed in as {ctx.guest_name}, room {ctx.room}. Type 'quit' to leave.")
    while True:
        try:
            message = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if message.casefold() in {"quit", "exit"}:
            break
        print("Concierge:", bot.route(message, ctx))

if __name__ == "__main__":
    main()
