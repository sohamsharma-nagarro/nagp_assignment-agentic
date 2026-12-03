"""Guest-admin authorization tests for the privileged MCP tool."""
import asyncio
from mcp_server import server as server_module


def test_add_guest_requires_admin_token(monkeypatch, tmp_path):
    monkeypatch.setattr(server_module, "HOSTEL_ADMIN_TOKEN", "secret-for-test")
    result = asyncio.run(server_module.admin_add_guest("Test Guest", "2099-01-01", "2099-01-03", "wrong-token"))
    assert result["error"].startswith("Unauthorized")


def test_admin_add_guest_allocates_next_id_and_free_room(monkeypatch, tmp_path):
    monkeypatch.setattr(server_module, "HOSTEL_ADMIN_TOKEN", "secret-for-test")
    monkeypatch.setattr(server_module, "_read", lambda filename: {
        "bookings.json": [
            {"guest_id": "G008", "name": "Existing", "room": "A", "checkin": "2099-01-01", "checkout": "2099-01-05", "status": "booked"}
        ],
        "rooms.json": {"rooms": ["A", "B"]},
    }[filename])
    stored = []
    monkeypatch.setattr(server_module, "_write", lambda filename, content: stored.extend(content))
    monkeypatch.setattr(server_module, "GUEST_ID_PREFIX", "G")
    monkeypatch.setattr(server_module, "GUEST_ID_WIDTH", 3)
    result = asyncio.run(server_module.admin_add_guest("New Guest", "2099-01-02", "2099-01-04", "secret-for-test"))
    assert result["status"] == "booked"
    assert result["guest_id"] == "G009"
    assert result["room"] == "B"
    assert stored[-1] == result
