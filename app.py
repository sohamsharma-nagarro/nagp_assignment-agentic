"""Interactive CLI. Unauthenticated sessions may start by registering a new guest."""
import os
from agents.orchestrator import Orchestrator
from core.context import Context


def main():
    ctx = Context(
        guest_id=os.getenv("HOSTEL_GUEST_ID", ""),
        room=os.getenv("HOSTEL_ROOM", ""),
        guest_name=os.getenv("HOSTEL_GUEST_NAME", ""),
    )
    bot = Orchestrator()
    if ctx.authenticated:
        print(f"Sunrise Hostel concierge for room {ctx.room}. Type 'quit' to leave.")
    else:
        print("Sunrise Hostel guest registration. Tell me you want to check in; we'll ask for your name and stay dates.")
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
