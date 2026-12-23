from datetime import datetime, timezone

import pytest
from fastapi.dependencies.utils import get_flat_dependant
from fastapi.routing import APIRoute

from app.core.security import create_access_token
from app.main import app
from app.models.models import (
    Destination,
    DifficultyLevel,
    OrganizerProfile,
    Review,
    Trek,
    User,
    UserRole,
    VerificationStatus,
)

# Values placed only in fields the public pages never show. A no-login response
# body should never contain any of them.
TREKKER_EMAIL = "trekker-sentinel-9001@example.com"
TREKKER_PHONE = "TREKKERPHONE0001"
ORGANIZER_ACCOUNT_EMAIL = "organizer-sentinel-9002@example.com"
ORGANIZER_ACCOUNT_PHONE = "ORGACCTPHONE0002"
ORGANIZER_CONTACT_EMAIL = "contact-sentinel-9003@example.com"
ORGANIZER_CONTACT_PHONE = "CONTACTPHONE0003"

SENTINELS = [
    TREKKER_EMAIL,
    TREKKER_PHONE,
    ORGANIZER_ACCOUNT_EMAIL,
    ORGANIZER_ACCOUNT_PHONE,
    ORGANIZER_CONTACT_EMAIL,
    ORGANIZER_CONTACT_PHONE,
]

ORGANIZER_PUBLIC_KEYS = {
    "id",
    "organization_name",
    "logo_url",
    "cover_image_url",
    "about",
    "website_url",
    "instagram_url",
    "verification_status",
    "created_at",
}

EXPECTED_PUBLIC_GETS = {
    "/api/v1/treks",
    "/api/v1/treks/{slug}",
    "/api/v1/organizers",
    "/api/v1/organizers/{organizer_id}",
    "/api/v1/destinations",
    "/api/v1/destinations/{slug}",
    "/api/v1/reviews/trek/{trek_id}",
}


@pytest.fixture()
def seeded(db_session):
    organizer_user = User(
        email=ORGANIZER_ACCOUNT_EMAIL,
        hashed_password="x",
        full_name="Organizer Person",
        phone_number=ORGANIZER_ACCOUNT_PHONE,
        role=UserRole.ORGANIZER,
    )
    trekker_user = User(
        email=TREKKER_EMAIL,
        hashed_password="x",
        full_name="Trekker Person",
        phone_number=TREKKER_PHONE,
        role=UserRole.TREKKER,
    )
    admin_user = User(
        email="admin-sentinel-9004@example.com",
        hashed_password="x",
        full_name="Admin Person",
        role=UserRole.ADMIN,
    )
    db_session.add_all([organizer_user, trekker_user, admin_user])
    db_session.flush()

    organizer_profile = OrganizerProfile(
        user_id=organizer_user.id,
        organization_name="Summit Seekers",
        about="We run night treks.",
        contact_email=ORGANIZER_CONTACT_EMAIL,
        contact_phone=ORGANIZER_CONTACT_PHONE,
        verification_status=VerificationStatus.VERIFIED,
    )
    destination = Destination(name="Skandagiri", slug="skandagiri", state="Karnataka")
    db_session.add_all([organizer_profile, destination])
    db_session.flush()

    trek = Trek(
        organizer_id=organizer_profile.id,
        destination_id=destination.id,
        title="Skandagiri Night Trek",
        slug="skandagiri-night-trek",
        trek_date=datetime.now(timezone.utc),
        duration_days=1,
        difficulty=DifficultyLevel.MODERATE,
        price=1500,
        total_seats=20,
        available_seats=20,
    )
    db_session.add(trek)
    db_session.flush()

    review = Review(
        user_id=trekker_user.id,
        trek_id=trek.id,
        rating=5,
        comment="Wonderful.",
    )
    db_session.add(review)
    db_session.commit()

    return {
        "trekker": trekker_user,
        "organizer_user": organizer_user,
        "admin": admin_user,
        "organizer_profile": organizer_profile,
        "destination": destination,
        "trek": trek,
        "review": review,
    }


def _auth(user):
    token = create_access_token(subject=user.id, role=user.role.value)
    return {"Authorization": f"Bearer {token}"}


def test_public_routes_return_200_and_no_private_values(client, seeded):
    trek = seeded["trek"]
    organizer = seeded["organizer_profile"]
    destination = seeded["destination"]

    paths = [
        "/api/v1/treks",
        f"/api/v1/treks/{trek.slug}",
        "/api/v1/organizers",
        f"/api/v1/organizers/{organizer.id}",
        "/api/v1/destinations",
        f"/api/v1/destinations/{destination.slug}",
        f"/api/v1/reviews/trek/{trek.id}",
    ]

    for path in paths:
        response = client.get(path)
        assert response.status_code == 200, (path, response.text)
        assert response.text.strip() not in ("", "[]", "null"), path
        body = response.text
        for sentinel in SENTINELS:
            assert sentinel not in body, f"{sentinel!r} present in {path}"


def test_review_user_has_only_public_keys(client, seeded):
    trek = seeded["trek"]
    response = client.get(f"/api/v1/reviews/trek/{trek.id}")
    assert response.status_code == 200
    reviews = response.json()
    assert len(reviews) == 1
    assert set(reviews[0]["user"].keys()) == {"id", "full_name"}


def test_public_organizer_object_has_only_public_keys(client, seeded):
    organizer = seeded["organizer_profile"]
    trek = seeded["trek"]

    standalone = client.get(f"/api/v1/organizers/{organizer.id}").json()
    assert set(standalone.keys()) == ORGANIZER_PUBLIC_KEYS

    in_list = client.get("/api/v1/organizers").json()
    assert set(in_list[0].keys()) == ORGANIZER_PUBLIC_KEYS

    nested = client.get(f"/api/v1/treks/{trek.slug}").json()["organizer"]
    assert set(nested.keys()) == ORGANIZER_PUBLIC_KEYS


def test_auth_me_still_returns_own_contact_details(client, seeded):
    response = client.get("/api/v1/auth/me", headers=_auth(seeded["organizer_user"]))
    assert response.status_code == 200
    body = response.text
    assert ORGANIZER_CONTACT_EMAIL in body
    assert ORGANIZER_CONTACT_PHONE in body


def test_admin_organizers_shows_contact_email_and_needs_login(client, seeded):
    unauth = client.get("/api/v1/admin/organizers")
    assert unauth.status_code == 401

    authed = client.get("/api/v1/admin/organizers", headers=_auth(seeded["admin"]))
    assert authed.status_code == 200
    assert ORGANIZER_CONTACT_EMAIL in authed.text


def test_organizer_reviews_hide_reviewer_contact(client, seeded):
    response = client.get(
        "/api/v1/organizers/me/reviews", headers=_auth(seeded["organizer_user"])
    )
    assert response.status_code == 200
    body = response.text
    assert TREKKER_EMAIL not in body
    assert TREKKER_PHONE not in body


def test_no_unexpected_public_get_routes():
    """Guard: a newly added no-login GET must be reviewed and listed here."""
    public_gets = set()
    for route in app.routes:
        if not isinstance(route, APIRoute):
            continue
        if "GET" not in route.methods:
            continue
        if not route.path.startswith("/api/v1"):
            continue
        flat = get_flat_dependant(route.dependant)
        if not flat.security_requirements:
            public_gets.add(route.path)

    assert public_gets == EXPECTED_PUBLIC_GETS
