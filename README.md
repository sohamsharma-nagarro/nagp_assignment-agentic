# Sunrise Hostel multi-agent concierge

The CLI session must be authenticated for existing-guest booking operations. Configure the logged-in guest using `HOSTEL_GUEST_ID`, `HOSTEL_ROOM`, and optionally `HOSTEL_GUEST_NAME` from the verified app session (never trust values typed in chat). For example:

```bash
HOSTEL_GUEST_ID=G001 HOSTEL_ROOM=305 HOSTEL_GUEST_NAME="John Smith" python app.py
```

A guest can then say “I will be check out on 05-12-2026 around 6:00 AM”. The assistant proposes checkout and waits for `APPROVE` or `REJECT`. A question such as “When is my check-out date?” remains a read-only booking lookup. If the session is not authenticated, the app explains how to configure the verified identity rather than sending checkout requests into guest registration.

New guests can register through chat by providing their name and stay dates. The server allocates the next guest ID and an available room and requests approval before creating a mock check-in.

Run automated tests with `pip install -r requirements.txt && pytest -q`.
