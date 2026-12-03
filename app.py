"""Minimal CLI; identity is provided by the logged-in-app context."""
from agents.orchestrator import Orchestrator
from core.context import Context


def main():
    bot = Orchestrator()
    ctx = Context()  # In a real app, construct this from the authenticated session.
    print("Sunrise Hostel concierge. Type 'quit' to leave.")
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
