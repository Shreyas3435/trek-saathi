"""API tests for the optional, nullable map location fields.

Covered: coordinate validation (half a pair, out of range, non-finite, the (0, 0)
sentinel), the rule that a label is required with a point, that an organizer may
only set a start point on their own trek, that the admin destination-location
route is admin-only and needs a source, and that an update which omits the
fields leaves a stored point unchanged while an explicit null clears it.
"""
import math

import pytest
from pydantic import ValidationError

from app.schemas.trek import DestinationLocationUpdate, TrekCreate
from tests.conftest import auth_header


def _create_trek_payload(slug, **extra):
    payload = {
        "title": f"Trek {slug}",
        "slug": slug,
        "destination_id": extra.pop("destination_id"),
        "trek_date": "2027-01-01T00:00:00+00:00",
        "duration_days": 2,
        "difficulty": "moderate",
        "price": 1500,
        "total_seats": 15,
    }
    payload.update(extra)
    return payload


# --- organizer start point on a trek -----------------------------------------


def test_organizer_sets_valid_start_point_on_create(client, world):
    payload = _create_trek_payload(
        "loc-create",
        destination_id=world["destination"].id,
        start_latitude=11.1111,
        start_longitude=22.2222,
        start_point_label="Testville meeting point",
        start_point_note="Synthetic test note (not a real place).",
    )
    resp = client.post("/api/v1/treks", json=payload, headers=auth_header(world["organizer1_user"]))
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["start_latitude"] == 11.1111
    assert body["start_longitude"] == 22.2222
    assert body["start_point_label"] == "Testville meeting point"
    assert body["start_point_note"] == "Synthetic test note (not a real place)."


def test_create_without_fields_leaves_point_empty(client, world):
    payload = _create_trek_payload("loc-none", destination_id=world["destination"].id)
    resp = client.post("/api/v1/treks", json=payload, headers=auth_header(world["organizer1_user"]))
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["start_latitude"] is None
    assert body["start_longitude"] is None


def test_half_a_pair_is_rejected(client, world):
    payload = _create_trek_payload(
        "loc-half",
        destination_id=world["destination"].id,
        start_latitude=13.5,
        start_point_label="Only lat",
    )
    resp = client.post("/api/v1/treks", json=payload, headers=auth_header(world["organizer1_user"]))
    assert resp.status_code == 422, resp.text


def test_point_without_label_is_rejected(client, world):
    payload = _create_trek_payload(
        "loc-nolabel",
        destination_id=world["destination"].id,
        start_latitude=13.5,
        start_longitude=77.6,
    )
    resp = client.post("/api/v1/treks", json=payload, headers=auth_header(world["organizer1_user"]))
    assert resp.status_code == 422, resp.text


def test_out_of_range_coordinates_are_rejected(client, world):
    for lat, lon in [(95.0, 77.0), (13.0, 200.0), (-91.0, 10.0)]:
        payload = _create_trek_payload(
            f"loc-range-{lat}-{lon}",
            destination_id=world["destination"].id,
            start_latitude=lat,
            start_longitude=lon,
            start_point_label="Out of range",
        )
        resp = client.post("/api/v1/treks", json=payload, headers=auth_header(world["organizer1_user"]))
        assert resp.status_code == 422, resp.text


def test_zero_zero_is_rejected(client, world):
    payload = _create_trek_payload(
        "loc-zero",
        destination_id=world["destination"].id,
        start_latitude=0.0,
        start_longitude=0.0,
        start_point_label="Null Island",
    )
    resp = client.post("/api/v1/treks", json=payload, headers=auth_header(world["organizer1_user"]))
    assert resp.status_code == 422, resp.text


def test_non_finite_coordinates_are_rejected():
    # Validated at the schema level: NaN / infinity are refused for both the
    # trek start point and the destination location. (Over the wire a NaN body
    # is caught by the same validator; it is asserted here directly because
    # FastAPI's 422 renderer cannot itself JSON-encode an echoed NaN input.)
    for bad in (float("nan"), float("inf"), float("-inf")):
        assert not math.isfinite(bad)
        with pytest.raises(ValidationError):
            TrekCreate(
                title="T",
                slug="s",
                destination_id="d",
                trek_date="2027-01-01T00:00:00+00:00",
                duration_days=1,
                difficulty="moderate",
                price=1,
                total_seats=1,
                start_latitude=bad,
                start_longitude=77.0,
                start_point_label="x",
            )
        with pytest.raises(ValidationError):
            DestinationLocationUpdate(
                latitude=bad,
                longitude=77.0,
                location_label="x",
                location_source="y",
            )


def test_update_without_fields_leaves_stored_point_unchanged(client, world):
    trek = world["make_trek"](world["org1"], "loc-keep")
    # Set the point through the API first.
    resp = client.patch(
        f"/api/v1/treks/{trek.id}",
        json={"start_latitude": 11.1111, "start_longitude": 22.2222, "start_point_label": "Test base"},
        headers=auth_header(world["organizer1_user"]),
    )
    assert resp.status_code == 200, resp.text

    # An update that does not mention the fields must leave the point intact.
    resp = client.patch(
        f"/api/v1/treks/{trek.id}",
        json={"price": 2000},
        headers=auth_header(world["organizer1_user"]),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["start_latitude"] == 11.1111
    assert body["start_longitude"] == 22.2222
    assert body["start_point_label"] == "Test base"


def test_update_with_nulls_clears_point(client, world):
    trek = world["make_trek"](world["org1"], "loc-clear")
    client.patch(
        f"/api/v1/treks/{trek.id}",
        json={"start_latitude": 11.1111, "start_longitude": 22.2222, "start_point_label": "Test base"},
        headers=auth_header(world["organizer1_user"]),
    )
    resp = client.patch(
        f"/api/v1/treks/{trek.id}",
        json={"start_latitude": None, "start_longitude": None},
        headers=auth_header(world["organizer1_user"]),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["start_latitude"] is None
    assert body["start_longitude"] is None


def test_other_organizer_cannot_set_start_point(client, world):
    trek = world["make_trek"](world["org1"], "loc-owner")
    resp = client.patch(
        f"/api/v1/treks/{trek.id}",
        json={"start_latitude": 13.5, "start_longitude": 77.6, "start_point_label": "X"},
        headers=auth_header(world["organizer2_user"]),
    )
    assert resp.status_code == 403, resp.text


# --- admin destination location route ----------------------------------------


def test_admin_sets_destination_location(client, world):
    dest = world["destination"]
    resp = client.patch(
        f"/api/v1/admin/destinations/{dest.id}/location",
        json={
            "latitude": 33.3333,
            "longitude": 44.4444,
            "location_label": "Fakehampton centre (not a trailhead)",
            "location_source": "Test source (made up)",
        },
        headers=auth_header(world["admin"]),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["latitude"] == 33.3333
    assert body["location_source"] == "Test source (made up)"


def test_admin_point_without_source_is_rejected(client, world):
    dest = world["destination"]
    resp = client.patch(
        f"/api/v1/admin/destinations/{dest.id}/location",
        json={"latitude": 33.3333, "longitude": 44.4444, "location_label": "Peak"},
        headers=auth_header(world["admin"]),
    )
    assert resp.status_code == 422, resp.text


def test_admin_null_clears_destination_location(client, world):
    dest = world["destination"]
    client.patch(
        f"/api/v1/admin/destinations/{dest.id}/location",
        json={
            "latitude": 33.3333,
            "longitude": 44.4444,
            "location_label": "Peak",
            "location_source": "Source",
        },
        headers=auth_header(world["admin"]),
    )
    resp = client.patch(
        f"/api/v1/admin/destinations/{dest.id}/location",
        json={"latitude": None, "longitude": None, "location_label": None, "location_source": None},
        headers=auth_header(world["admin"]),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["latitude"] is None
    assert body["location_label"] is None
    assert body["location_source"] is None


def test_non_admin_cannot_set_destination_location(client, world):
    dest = world["destination"]
    for user in (world["organizer1_user"], world["trekker1"]):
        resp = client.patch(
            f"/api/v1/admin/destinations/{dest.id}/location",
            json={
                "latitude": 33.3333,
                "longitude": 44.4444,
                "location_label": "Peak",
                "location_source": "Source",
            },
            headers=auth_header(user),
        )
        assert resp.status_code == 403, resp.text


def test_destination_location_is_public(client, world):
    dest = world["destination"]
    client.patch(
        f"/api/v1/admin/destinations/{dest.id}/location",
        json={
            "latitude": 33.3333,
            "longitude": 44.4444,
            "location_label": "Peak",
            "location_source": "Source",
        },
        headers=auth_header(world["admin"]),
    )
    # No auth header: the field is meant to be public.
    resp = client.get(f"/api/v1/destinations/{dest.slug}")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["latitude"] == 33.3333
    assert body["location_label"] == "Peak"
