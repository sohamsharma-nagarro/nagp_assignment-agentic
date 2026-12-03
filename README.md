# Sunrise Hostel multi-agent concierge

The demo uses configuration and mock JSON files instead of personal names, room numbers, dates, or kitchen hours embedded in application logic.

## Required authenticated context

Set these values through the application's verified login/session (or environment variables for the CLI demo):

- `HOSTEL_GUEST_ID`
- `HOSTEL_ROOM`
- `HOSTEL_GUEST_NAME`

The guest can never supply those values through chat.

## Run

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
HOSTEL_GUEST_ID=G001 HOSTEL_ROOM=305 HOSTEL_GUEST_NAME="John Smith" python app.py
pytest -q
```

## Configuration

- `MAX_MODEL_CALLS`, `MAX_TOOL_CALLS`, and `KITCHEN_TIMEZONE` are environment-configurable in `config.py`.
- Mock guests, room numbers, and dates live in `data/bookings.json`.
- Menu, allergens, prices, and stock live in `data/menu.json`.
- Opening and closing hours live in `data/kitchen_hours.json`.

## Behavior

- Booking reads and state changes are handled by the Booking MCP tools.
- Creating a booking requires missing-date clarification and explicit approval.
- Kitchen reads and orders are handled only by Kitchen MCP tools.
- All mutations validate the authenticated context and server-side data again.
