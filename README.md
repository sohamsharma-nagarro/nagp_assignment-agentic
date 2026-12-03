# Sunrise Hostel multi-agent concierge

## Run the CLI

```bash
pip install -r requirements.txt
python app.py
```

When prompted, enter an active guest ID from `data/bookings.json` (for example `G001`), or press Enter to register a new guest. The CLI loads the associated name and room from mock data, so you don't have to set the environment variables for a local demo. Alternatively, set `HOSTEL_GUEST_ID`; the room and name are still looked up from the booking fixture.

This guest-ID prompt is only a convenience for the fictional mock-data demo; it is not secure authentication. A real app must provide identity from its verified login/session, and must not accept room or guest identity from chat.

Example authenticated session:

```text
Guest ID: G001
You: Is the kitchen open now?
Concierge: Kitchen is open/closed now. Menu: ...
You: Order a veg sandwich and a coffee to my room.
Concierge: Please confirm order ... Reply APPROVE or REJECT.
```

A guest asking for breakfast at 6 AM is told the breakfast service hours from `data/kitchen_hours.json`; future scheduled orders are not supported. Orders require an item name and kitchen availability now, then explicit approval.

New guests may register in chat by providing their name and stay dates. After approving, the server assigns a sequential guest ID and an available room. Booking, kitchen, menu, and hour fixtures are under `data/`.

Run tests with `pytest -q`.
