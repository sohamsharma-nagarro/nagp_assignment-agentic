"""Minimal CLI; identity comes from the authenticated app session, not guest text."""
import os
from agents.orchestrator import Orchestrator
from core.context import Context


def main():
    bot = Orchestrator()
    # Demo login profile. A real application must populate these from its verified session.
    # Chat messages cannot modify this context.
    ctx = Context(
        guest_id=os.getenv("HOSTEL_GUEST_ID", "G006"),
        room=os.getenv("HOSTEL_ROOM", "222"),
    )
    print(f"Sunrise Hostel concierge for room {ctx.room}. Type 'quit' to leave.")
    while True:
        try:
            message = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if message.lower() in {"quit", "exit"}:
            break
        print("Concierge:", bot.route(message, ctx))

if __name__ == "__main__":
    main()
