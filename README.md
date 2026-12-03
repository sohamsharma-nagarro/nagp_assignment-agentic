# Sunrise Hostel multi-agent concierge

A small, runnable, deterministic Python demo of an orchestrator delegating to Booking and Kitchen specialists. It uses fictional JSON fixtures and FastMCP clients/server; no hosted model, API key, or real hostel integration is required.

## Run

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
python app.py
pytest -q
```

The app's authenticated guest and room come from `Context`; chat cannot override them. The demo profile can be configured through `HOSTEL_GUEST_ID` and `HOSTEL_ROOM`. Check-in, checkout, booking creation, and food orders require explicit approval. Use `APPROVE` or `REJECT` to resolve the current proposal.

### Create a booking

Ask to book/reserve and provide both dates, for example: “Create a booking from 2027-01-10 to 2027-01-12”. If dates are missing or invalid, the assistant asks for clarification or refuses the invalid range. The app supplies guest identity and assigned room; users cannot create a booking for another room by typing a room number. The proposal requires approval before the mock booking is created. New bookings live in server memory for this demo process and can be viewed using “Show my booking”. The server rejects duplicate active bookings and overlapping reservations for the assigned room.

### Kitchen

Ask for an available menu item, e.g. “Order a veg sandwich and a coffee to my room.” Kitchen orders are accepted only during the configured hours, after stock validation and guest approval.

The MCP server can also be launched independently over stdio with `python -m mcp_server.server`. Specialists use MCP clients to discover and invoke allow-listed tools. FastMCP provides the in-process client transport in the demo.

## Design and safety

- The orchestrator owns conversation history, routing, complete delegated instructions, and pending approvals.
- Booking and Kitchen specialists have isolated MCP tool allow-lists. The MCP server validates trusted guest and room context on each call.
- Approval is enforced in code and configured in `config.py`; the server validates status, booking dates, room conflicts, kitchen hours, and stock again.
- Tool and specialist call limits are enforced per request. This deterministic demo makes zero hosted-model calls.

Mock data lives in `data/`. The fixtures include checked-out and not-yet-arrived guests, a zero-stock menu item, and a peanut-containing item. Tests cover MCP isolation, booking creation and rejection, check-in/out transitions, authenticated-room isolation, kitchen approval, and memory/follow-ups. Booking/order mutations are mock-only and are not persisted to fixture files.
