"""API tests for booking details: visibility rules, IDOR protection (404 not
403), the three-rule disclosure gate, validation, and deletion on reject/cancel.

Sentinel strings for the participant list and emergency contact are asserted to
be absent from the raw response body whenever they must be hidden, so we catch
a leak even if a key is renamed."""
from datetime import timedelta

from app.models.models import BookingStatus
from tests.conftest import auth_header

EMERGENCY_NAME = "Emergency Person"
EMERGENCY_PHONE = "9000000444"
PARTICIPANT_NAME = "Person 1"


def _valid_payload(n=2):
    return {
        "participants": [{"name": f"Guest {i + 1}", "age": 25 + i} for i in range(n)],
        "emergency_contact_name": "Kin Person",
        "emergency_contact_phone": "+91 98765-43210",
    }


# --- read access -------------------------------------------------------------


def test_trekker_reads_own_booking(client, world):
    trek = world["make_trek"](world["org1"], "read-own")
    booking = world["make_booking"](world["trekker1"], trek)

    resp = client.get(f"/api/v1/bookings/{booking.id}", headers=auth_header(world["trekker1"]))
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["id"] == booking.id
    assert body["trek"]["slug"] == "read-own"
    assert body["trekker"]["full_name"] == "Trekker One"


def test_trek_organizer_reads_booking(client, world):
    trek = world["make_trek"](world["org1"], "read-org")
    booking = world["make_booking"](world["trekker1"], trek)

    resp = client.get(f"/api/v1/bookings/{booking.id}", headers=auth_header(world["organizer1_user"]))
    assert resp.status_code == 200, resp.text
    assert resp.json()["id"] == booking.id


# --- IDOR: others get the same 404, no login gets 401 ------------------------


def test_other_users_and_admin_get_404_on_all_methods(client, world):
    trek = world["make_trek"](world["org1"], "idor")
    booking = world["make_booking"](world["trekker1"], trek)
    url = f"/api/v1/bookings/{booking.id}"
    details_url = f"{url}/details"

    for user in (world["trekker2"], world["organizer2_user"], world["admin"]):
        hdr = auth_header(user)
        assert client.get(url, headers=hdr).status_code == 404
        assert client.put(details_url, json=_valid_payload(), headers=hdr).status_code == 404
        assert client.delete(details_url, headers=hdr).status_code == 404


def test_missing_booking_gives_same_404(client, world):
    # A non-existent id looks identical to someone else's booking.
    resp = client.get("/api/v1/bookings/does-not-exist", headers=auth_header(world["trekker1"]))
    assert resp.status_code == 404


def test_no_token_gives_401(client, world):
    trek = world["make_trek"](world["org1"], "noauth")
    booking = world["make_booking"](world["trekker1"], trek)
    assert client.get(f"/api/v1/bookings/{booking.id}").status_code == 401
    assert client.put(f"/api/v1/bookings/{booking.id}/details", json=_valid_payload()).status_code == 401
    assert client.delete(f"/api/v1/bookings/{booking.id}/details").status_code == 401


def test_organizer_cannot_write_even_own_trek(client, world):
    trek = world["make_trek"](world["org1"], "org-no-write")
    booking = world["make_booking"](world["trekker1"], trek)
    hdr = auth_header(world["organizer1_user"])
    assert client.put(f"/api/v1/bookings/{booking.id}/details", json=_valid_payload(), headers=hdr).status_code == 404
    assert client.delete(f"/api/v1/bookings/{booking.id}/details", headers=hdr).status_code == 404


# --- three-rule disclosure gate ----------------------------------------------


def _assert_hidden(body_text, json_body):
    assert EMERGENCY_NAME not in body_text
    assert EMERGENCY_PHONE not in body_text
    assert PARTICIPANT_NAME not in body_text
    assert json_body["details"] is None


def test_organizer_hidden_while_pending(client, world):
    trek = world["make_trek"](world["org1"], "gate-pending")
    booking = world["make_booking"](world["trekker1"], trek, status=BookingStatus.PENDING, with_details=True)

    resp = client.get(f"/api/v1/bookings/{booking.id}", headers=auth_header(world["organizer1_user"]))
    assert resp.status_code == 200
    _assert_hidden(resp.text, resp.json())
    assert resp.json()["details_state"] == "not_confirmed"


def test_organizer_hidden_when_unverified(client, world):
    trek = world["make_trek"](world["org2"], "gate-unverified")  # org2 is pending
    booking = world["make_booking"](world["trekker1"], trek, status=BookingStatus.CONFIRMED, with_details=True)

    resp = client.get(f"/api/v1/bookings/{booking.id}", headers=auth_header(world["organizer2_user"]))
    assert resp.status_code == 200
    _assert_hidden(resp.text, resp.json())
    assert resp.json()["details_state"] == "organizer_not_verified"


def test_organizer_hidden_after_window(client, world):
    past = world["now"] - timedelta(days=30)
    trek = world["make_trek"](world["org1"], "gate-window", trek_date=past, duration_days=1)
    booking = world["make_booking"](world["trekker1"], trek, status=BookingStatus.CONFIRMED, with_details=True)

    resp = client.get(f"/api/v1/bookings/{booking.id}", headers=auth_header(world["organizer1_user"]))
    assert resp.status_code == 200
    _assert_hidden(resp.text, resp.json())
    assert resp.json()["details_state"] == "window_ended"


def test_organizer_sees_details_when_confirmed_and_verified(client, world):
    trek = world["make_trek"](world["org1"], "gate-ready")
    booking = world["make_booking"](world["trekker1"], trek, status=BookingStatus.CONFIRMED, with_details=True)

    resp = client.get(f"/api/v1/bookings/{booking.id}", headers=auth_header(world["organizer1_user"]))
    assert resp.status_code == 200
    body = resp.json()
    assert body["details_state"] == "ready"
    assert body["details"] is not None
    assert EMERGENCY_NAME in resp.text
    assert body["details"]["participants"][0]["name"] == PARTICIPANT_NAME


def test_trekker_always_sees_own_details(client, world):
    trek = world["make_trek"](world["org1"], "trekker-own-details")
    booking = world["make_booking"](world["trekker1"], trek, status=BookingStatus.PENDING, with_details=True)

    resp = client.get(f"/api/v1/bookings/{booking.id}", headers=auth_header(world["trekker1"]))
    assert resp.status_code == 200
    assert resp.json()["details"] is not None
    assert EMERGENCY_NAME in resp.text


# --- organizer contact disclosure to the trekker -----------------------------


def test_trekker_gets_organizer_contact_only_once_confirmed(client, world):
    trek = world["make_trek"](world["org1"], "org-contact")
    pending = world["make_booking"](world["trekker1"], trek, status=BookingStatus.PENDING)
    resp = client.get(f"/api/v1/bookings/{pending.id}", headers=auth_header(world["trekker1"]))
    assert resp.json()["organizer_contact"] is None
    assert "org1-contact@test.dev" not in resp.text

    confirmed = world["make_booking"](world["trekker1"], trek, status=BookingStatus.CONFIRMED)
    resp = client.get(f"/api/v1/bookings/{confirmed.id}", headers=auth_header(world["trekker1"]))
    assert resp.json()["organizer_contact"]["email"] == "org1-contact@test.dev"


# --- deletion on reject / cancel, and 409 ------------------------------------


def test_reject_deletes_details_and_put_then_409(client, world):
    trek = world["make_trek"](world["org1"], "reject-del")
    booking = world["make_booking"](world["trekker1"], trek, status=BookingStatus.PENDING, with_details=True)

    # Organizer rejects.
    resp = client.patch(
        f"/api/v1/bookings/{booking.id}/status",
        json={"status": "rejected"},
        headers=auth_header(world["organizer1_user"]),
    )
    assert resp.status_code == 200

    # Details are gone; the trekker now sees state "closed".
    resp = client.get(f"/api/v1/bookings/{booking.id}", headers=auth_header(world["trekker1"]))
    assert resp.json()["details"] is None
    assert resp.json()["details_state"] == "closed"

    # A later save is refused.
    resp = client.put(
        f"/api/v1/bookings/{booking.id}/details", json=_valid_payload(),
        headers=auth_header(world["trekker1"]),
    )
    assert resp.status_code == 409


def test_cancel_deletes_details(client, world):
    trek = world["make_trek"](world["org1"], "cancel-del")
    booking = world["make_booking"](world["trekker1"], trek, status=BookingStatus.CONFIRMED, with_details=True)

    resp = client.patch(
        f"/api/v1/bookings/{booking.id}/status",
        json={"status": "cancelled"},
        headers=auth_header(world["organizer1_user"]),
    )
    assert resp.status_code == 200
    resp = client.get(f"/api/v1/bookings/{booking.id}", headers=auth_header(world["trekker1"]))
    assert resp.json()["details"] is None


# --- save round-trip and validation ------------------------------------------


def test_put_saves_and_normalizes_phone(client, world):
    trek = world["make_trek"](world["org1"], "save-ok")
    booking = world["make_booking"](world["trekker1"], trek, num_participants=2)

    resp = client.put(
        f"/api/v1/bookings/{booking.id}/details", json=_valid_payload(2),
        headers=auth_header(world["trekker1"]),
    )
    assert resp.status_code == 200, resp.text
    details = resp.json()["details"]
    assert len(details["participants"]) == 2
    # spaces and dashes removed
    assert details["emergency_contact_phone"] == "+919876543210"

    # Persisted: a fresh read returns the same.
    resp = client.get(f"/api/v1/bookings/{booking.id}", headers=auth_header(world["trekker1"]))
    assert resp.json()["details"]["emergency_contact_name"] == "Kin Person"


def test_wrong_headcount_gives_422(client, world):
    trek = world["make_trek"](world["org1"], "bad-count")
    booking = world["make_booking"](world["trekker1"], trek, num_participants=2)
    resp = client.put(
        f"/api/v1/bookings/{booking.id}/details", json=_valid_payload(3),
        headers=auth_header(world["trekker1"]),
    )
    assert resp.status_code == 422


def test_bad_phone_gives_422(client, world):
    trek = world["make_trek"](world["org1"], "bad-phone")
    booking = world["make_booking"](world["trekker1"], trek, num_participants=1)
    payload = _valid_payload(1)
    payload["emergency_contact_phone"] = "123456789"  # 9 digits
    resp = client.put(
        f"/api/v1/bookings/{booking.id}/details", json=payload,
        headers=auth_header(world["trekker1"]),
    )
    assert resp.status_code == 422


def test_age_zero_gives_422(client, world):
    trek = world["make_trek"](world["org1"], "bad-age")
    booking = world["make_booking"](world["trekker1"], trek, num_participants=1)
    payload = _valid_payload(1)
    payload["participants"][0]["age"] = 0
    resp = client.put(
        f"/api/v1/bookings/{booking.id}/details", json=payload,
        headers=auth_header(world["trekker1"]),
    )
    assert resp.status_code == 422


def test_unknown_field_gives_422(client, world):
    trek = world["make_trek"](world["org1"], "bad-extra")
    booking = world["make_booking"](world["trekker1"], trek, num_participants=1)
    payload = _valid_payload(1)
    payload["blood_group"] = "O+"
    resp = client.put(
        f"/api/v1/bookings/{booking.id}/details", json=payload,
        headers=auth_header(world["trekker1"]),
    )
    assert resp.status_code == 422


def test_delete_details_is_204_even_when_empty(client, world):
    trek = world["make_trek"](world["org1"], "del-empty")
    booking = world["make_booking"](world["trekker1"], trek)
    # no details yet
    assert client.delete(f"/api/v1/bookings/{booking.id}/details", headers=auth_header(world["trekker1"])).status_code == 204
    # and again
    assert client.delete(f"/api/v1/bookings/{booking.id}/details", headers=auth_header(world["trekker1"])).status_code == 204


# --- list endpoints stay clean ------------------------------------------------


def test_my_bookings_and_requests_resolve_without_emergency_data(client, world):
    trek = world["make_trek"](world["org1"], "lists")
    world["make_booking"](world["trekker1"], trek, status=BookingStatus.CONFIRMED, with_details=True)

    mine = client.get("/api/v1/bookings/my-bookings", headers=auth_header(world["trekker1"]))
    assert mine.status_code == 200
    assert EMERGENCY_NAME not in mine.text
    assert EMERGENCY_PHONE not in mine.text

    reqs = client.get("/api/v1/bookings/organizer/requests", headers=auth_header(world["organizer1_user"]))
    assert reqs.status_code == 200
    assert EMERGENCY_NAME not in reqs.text
    assert EMERGENCY_PHONE not in reqs.text
    # The request list now carries the trek.
    assert reqs.json()[0]["trek"]["slug"] == "lists"


def test_requests_hide_contact_for_rejected(client, world):
    trek = world["make_trek"](world["org1"], "req-hide")
    booking = world["make_booking"](world["trekker1"], trek, status=BookingStatus.PENDING)
    client.patch(
        f"/api/v1/bookings/{booking.id}/status",
        json={"status": "rejected"},
        headers=auth_header(world["organizer1_user"]),
    )
    reqs = client.get("/api/v1/bookings/organizer/requests", headers=auth_header(world["organizer1_user"]))
    row = next(r for r in reqs.json() if r["id"] == booking.id)
    assert row["user"]["email"] is None
    assert row["user"]["phone_number"] is None
    assert row["contact_phone"] is None
