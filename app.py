"""Minimal interactive CLI using a verified app/session context."""
import os
from agents.orchestrator import Orchestrator
from core.context import Context


def main():
    try:
        ctx = Context(
            guest_id=os.getenv("HOSTEL_GUEST_ID", ""),
            room=os.getenv("HOSTEL_ROOM", ""),
            guest_name=os.getenv("HOSTEL_GUEST_NAME", ""),
        )
        ctx.validate()
    except ValueError as exc:
        raise SystemExit(str(exc) + "\nSet HOSTEL_GUEST_ID, HOSTEL_ROOM, and HOSTEL_GUEST_NAME.")

    bot = Orchestrator()
    print(f"Sunrise Hostel concierge for room {ctx.room}. Type 'quit' to leave.")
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
