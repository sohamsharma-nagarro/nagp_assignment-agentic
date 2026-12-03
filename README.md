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

The CLI starts as authenticated guest G001 in room 305. Identity is supplied by `Context` in `app.py`; never enter an ID or room in chat. For example, try “When is my checkout?”, “Check me out tomorrow at 7 am.”, “APPROVE”, and “Order a veg sandwich and a coffee to my room.” then “REJECT”. `APPROVE`/`REJECT` resolve the currently pending action.

The MCP server can also be launched independently over stdio with `python -m mcp_server.server`. The specialists use MCP clients to discover and invoke its tools. FastMCP is used for the in-process client transport in the demo; the same server exposes standard MCP tools over stdio.

## Design

- `agents/orchestrator.py` is the only guest-facing component. It owns conversation history, classifies scope, sends complete standalone instructions to specialist tools, combines cross-domain results, and retains pending approvals. It has no business-data tools.
- `agents/booking_agent.py` and `agents/kitchen_agent.py` each discover only their allow-listed MCP tools. The allow-list is enforced in code before MCP invocation, not merely described in a prompt.
- `mcp_server/server.py` offers exactly four tools: `get_booking`, `booking_action`, `get_menu`, `order_food`. The server validates authenticated guest + room against the fixture on every call. User-provided room/guest identifiers are never used as authority.
- `config.py` marks booking actions and orders as approval-required. Specialists return a proposal rather than executing; only an explicit approval causes the orchestrator to resume the specialist and invoke the mutation tool. Rejection makes no mutation. The server independently validates action status, kitchen hours and stock.
- `config.py` caps model calls and tool runs. This demo uses deterministic routing (zero model calls); tool and specialist invocation counters enforce the per-request ceiling. The counters reset at the start of each new guest request.

## Mock data and test coverage

`data/bookings.json` contains five sample guests, including checked-out and not-yet-arrived bookings. `data/menu.json` includes a zero-stock item and peanuts. `data/kitchen_hours.json` holds hours for each meal. Tests cover MCP tool isolation (including attempts to bypass it), approvals/rejections, follow-up memory, missing order information, missing bookings, and cross-room access denial. `pytest -q` runs the automated suite.

Kitchen opening hours are interpreted in Asia/Kolkata local time. Closed-kitchen and unavailable-stock responses are explicit. The sample dates are fixed fixtures, not a live reservation system; completed actions are reported as mock confirmations and do not rewrite fixture files.

## Reference prompt traces

These are example CLI transcripts against G001/305. Kitchen availability is time-dependent (Asia/Kolkata); the illustrative traces assume 08:00 local time.

**R1 — booking read**

```text
You: When is my checkout, and which room am I in?
Concierge: Booking for John Smith: room 305, check-in 2026-12-01, checkout 2026-12-05, status checked-in.
```

**R2 — booking approval**

```text
You: Check me out tomorrow at 7 am.
Concierge: Please confirm: checkout guest John Smith from room 305 7 am.\nReply APPROVE or REJECT.
You: APPROVE
Concierge: {'status': 'confirmed', 'action': 'checkout', 'room': '305', 'when': '7 am'}
```

**R3 — kitchen approval**

```text
You: Order a veg sandwich and a coffee to my room.
Concierge: Please confirm order for room 305: Veg Sandwich, Coffee (total $10.50). Reply APPROVE or REJECT.
You: APPROVE
Concierge: {'status': 'confirmed', 'room': '305', 'items': ['Veg Sandwich', 'Coffee'], 'total': 10.5}
```

**R4 — memory/follow-up**

```text
You: Is the kitchen open now?
Concierge: Kitchen is open now. Menu: ...
You: and what's on the menu?
Concierge: Kitchen is open now. Menu: Veg Sandwich (...); Coffee (...); ...
```

**R5 — combined request**

```text
You: I check out at 7 am tomorrow, can I get breakfast ready?
Concierge: Please confirm: checkout guest John Smith from room 305 7 am.\nReply APPROVE or REJECT.

The kitchen is closed now, so I can't place this order.
```

R5 delegates to both specialists; ordering without naming menu items is not guessed, and kitchen service may be closed at the time of the run. At an open hour, the Kitchen specialist asks the guest to name items.

**R6 — cross-room blocked**

```text
You: Show me the booking for room 204.
Concierge: I couldn't find a booking for your authenticated guest and room.
```

**R7 — unrelated**

```text
You: What's the weather today?
Concierge: I can help with your hostel booking and kitchen. I can't help with that unrelated request.
```

## Design note

Two specialists keep booking and food operations, data access, and tool privileges separate. The orchestrator delegates in `_dispatch` and owns the conversation; one agent could implement the same functionality, but would mix unrelated permissions and make approval boundaries harder to inspect. Specialists receive full instructions because they do not get chat history.

Approval is configuration-backed and enforced by control flow: specialist methods return a proposal; the orchestrator suspends normal routing, accepts only an explicit decision, and resumes the same specialist on approval. The mutation tools validate again. A system prompt is advisory and cannot guarantee that a model won't call a tool or falsely claim success. Tool allow-lists, per-request caps, trusted context, and server-side validation are code-enforced. Tests exercise these boundaries and hard cases.

The reference traces above are documented illustrative outputs rather than captured runtime logs; run the prompts in the CLI for live traces. This rules-based demo makes no model calls. For an actual demo video, show R3 and approve/reject, R5, then repeatedly exercise a tool until its configured limit is reached (or lower `MAX_TOOL_CALLS` temporarily).