# Sunrise Hostel Concierge

A mock-data Python implementation of the orchestrator assignment. The orchestrator is the sole guest-facing component and retains chat history. It delegates complete requests to independent Booking and Kitchen specialists; each uses an allow-listed MCP client. The deterministic demo requires no model API key (model calls are zero); specialist and tool invocation limits are enforced in code.

## Setup and run

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
pytest -q
```

Sign in to a mock guest from `data/bookings.json`:

```bash
HOSTEL_GUEST_ID=G001 python app.py
```

The CLI looks up the guest's room and name from the mock booking fixture. Guest IDs and room numbers typed in chat are never used as identity. In a real app, inject identity from its authenticated session instead. Booking/menu data and dates are fixtures; inventory is configurable in `data/rooms.json`, hours in `data/kitchen_hours.json`, menu/stock in `data/menu.json`.

## Authorized guest administration

Only an administrator with the server-side credential can add a guest. Set the credential in the environment where the MCP server/admin command runs, then invoke the separate module (not the guest chatbot):

```bash
export HOSTEL_ADMIN_TOKEN='set-a-secret-outside-source-control'
python -m core.guest_admin
```

The module prompts privately for the credential, name, and ISO check-in/check-out dates. The MCP server validates authorization, assigns the next configured guest ID, chooses an available room from inventory, and appends the confirmed mock booking to `data/bookings.json`. The admin tool is not exposed to Booking or Kitchen specialists. Never use fixture/demo credentials in production.

Runtime settings are environment configurable: `MAX_MODEL_CALLS`, `MAX_TOOL_CALLS`, `KITCHEN_TIMEZONE`, `GUEST_ID_PREFIX`, `GUEST_ID_WIDTH`, and `HOSTEL_ADMIN_TOKEN`. No guest/room IDs, names, dates, menu items, kitchen hours, or inventory values are embedded as runtime identities in agent logic; mock records remain in plain data files as requested.

## Safety and flows

- Booking reads need no approval; check-in and checkout proposals wait for explicit `APPROVE`/`REJECT`. State and confirmation are validated by the MCP server.
- Kitchen reports menu, stock, allergens and whether service is open. An order is rejected if the kitchen is closed or an item is unavailable; otherwise it pauses for explicit approval, and successful placement decrements mock stock.
- Future scheduled kitchen orders are not supported. The agent explains configured hours and asks for a menu item if missing.
- An unavailable booking, another room's booking, missing order information, and out-of-scope requests receive clear replies.
- MCP server has booking read/action and kitchen menu/order tools plus a separate privileged guest-admin tool. Specialist allowlists prevent cross-domain access. Approval gates and call limits are code-enforced rather than prompt-only.

## Automated tests

`pytest -q` covers MCP tool discovery isolation, booking read/action approval, kitchen approval and follow-up memory, privacy, out-of-scope requests, missing authentication, admin authorization, and available-room/next-ID assignment. Tests use temporary/mock data and do not require a live model.

## Design note

Separate Booking and Kitchen specialists keep tool authority and business rules bounded; one general agent could answer these requests, but mixing booking mutations with kitchen stock/ordering would make least-privilege boundaries harder to test. Delegation and complete instructions are in `agents/orchestrator.py`; the orchestrator alone owns memory and pending approvals.

Approval is not entrusted to system prompts: `APPROVAL_REQUIRED` config, pending transaction state, and resume control flow pause risky tools, while MCP repeats validation. Code-enforced tool allowlists, trusted app context, per-request caps, server-side date/stock/availability checks, and admin-token authorization provide enforceable boundaries. Tests cover each boundary and failure case listed above.
