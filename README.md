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

The CLI demo login is Soham Sharma, guest G006 in room 222, with a booked arrival date of 2026-12-03. Try “I am checking in room 222 today at 10:22 AM”, approve the proposed check-in, ask about your booking, then request checkout. Check-in and checkout both require explicit approval. The demo profile can be changed with `HOSTEL_GUEST_ID` and `HOSTEL_ROOM`; in a deployed application these must come from the verified login/session, never from chat input. The assistant does not accept a room number in chat as proof of identity.

Kitchen orders use the same authenticated room, require the kitchen to be open, and require approval before placement. Ask for a menu item by name, e.g. “Order a veg sandwich and a coffee to my room.” `APPROVE` and `REJECT` resolve the currently pending action.

The MCP server can also be launched independently over stdio with `python -m mcp_server.server`. Specialists use MCP clients to discover and invoke its tools. FastMCP is used for the in-process client transport in the demo; the server also exposes standard MCP tools over stdio.

## Design and safety

- `agents/orchestrator.py` is the only guest-facing component. It owns conversation history, classifies scope, sends complete standalone instructions to specialist tools, combines cross-domain results, and retains pending approvals. It has no business-data tools.
- `agents/booking_agent.py` and `agents/kitchen_agent.py` each discover only their allow-listed MCP tools. The allow-list is enforced in code before MCP invocation.
- `mcp_server/server.py` offers exactly four tools: `get_booking`, `booking_action`, `get_menu`, `order_food`. The server validates authenticated guest + room against the fixture on every call. User-provided room/guest identifiers are never authoritative.
- `config.py` marks booking actions and orders as approval-required. Specialists return a proposal rather than executing; only an explicit approval causes the orchestrator to resume the specialist and invoke the mutation tool. The server independently validates action status, kitchen hours and stock.
- `config.py` caps model calls and tool runs. The demo uses deterministic routing (zero model calls); tool and specialist invocation counters enforce per-request ceilings.

## Mock data and tests

`data/bookings.json` contains six sample guests, including checked-out and not-yet-arrived bookings. `data/menu.json` includes a zero-stock item and peanuts. `data/kitchen_hours.json` holds hours for each meal. Tests cover MCP tool isolation, identity/room protection, check-in/check-out approval and status transitions, kitchen approval/rejection, follow-up memory, missing order information, and unavailable bookings/items.

Kitchen hours are interpreted in Asia/Kolkata local time. Kitchen-closed and out-of-stock responses are explicit. Sample actions update in-memory mock runtime state only; no real bookings or orders are changed.
