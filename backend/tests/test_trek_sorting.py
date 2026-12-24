from datetime import datetime, timedelta, timezone

import pytest

from app.models.models import (
    Destination,
    DifficultyLevel,
    OrganizerProfile,
    Trek,
    User,
    UserRole,
    VerificationStatus,
)


@pytest.fixture()
def sortable_treks(db_session):
    """Three active treks whose date, price and creation time all disagree, so
    each sort option produces a distinct, unambiguous order."""
    now = datetime.now(timezone.utc)

    organizer_user = User(
        email="sort-organizer@test.dev",
        hashed_password="x",
        full_name="Sort Organizer",
        role=UserRole.ORGANIZER,
    )
    db_session.add(organizer_user)
    db_session.flush()

    organizer_profile = OrganizerProfile(
        user_id=organizer_user.id,
        organization_name="Sort Org",
        verification_status=VerificationStatus.VERIFIED,
    )
    destination = Destination(name="Sort Peak", slug="sort-peak", state="Karnataka")
    db_session.add_all([organizer_profile, destination])
    db_session.flush()

    def make(slug, days_out, price, created_days_ago):
        trek = Trek(
            organizer_id=organizer_profile.id,
            destination_id=destination.id,
            title=f"Trek {slug}",
            slug=slug,
            trek_date=now + timedelta(days=days_out),
            duration_days=1,
            difficulty=DifficultyLevel.MODERATE,
            price=price,
            total_seats=10,
            available_seats=10,
            created_at=now - timedelta(days=created_days_ago),
        )
        db_session.add(trek)
        return trek

    # slug  date        price   created
    make("trek-a", days_out=10, price=3000, created_days_ago=3)
    make("trek-b", days_out=20, price=1000, created_days_ago=1)
    make("trek-c", days_out=5, price=2000, created_days_ago=2)
    db_session.commit()


def _slugs(response):
    assert response.status_code == 200, response.text
    return [t["slug"] for t in response.json()]


def test_default_sort_is_soonest_first(client, sortable_treks):
    # No sort param: unchanged historical behaviour (trek_date ascending).
    assert _slugs(client.get("/api/v1/treks")) == ["trek-c", "trek-a", "trek-b"]


def test_sort_date_asc(client, sortable_treks):
    assert _slugs(client.get("/api/v1/treks?sort=date_asc")) == ["trek-c", "trek-a", "trek-b"]


def test_sort_date_desc(client, sortable_treks):
    assert _slugs(client.get("/api/v1/treks?sort=date_desc")) == ["trek-b", "trek-a", "trek-c"]


def test_sort_price_asc(client, sortable_treks):
    assert _slugs(client.get("/api/v1/treks?sort=price_asc")) == ["trek-b", "trek-c", "trek-a"]


def test_sort_price_desc(client, sortable_treks):
    assert _slugs(client.get("/api/v1/treks?sort=price_desc")) == ["trek-a", "trek-c", "trek-b"]


def test_sort_newest(client, sortable_treks):
    # created_at descending: trek-b (1d ago), trek-c (2d), trek-a (3d).
    assert _slugs(client.get("/api/v1/treks?sort=newest")) == ["trek-b", "trek-c", "trek-a"]


def test_sort_combines_with_filters(client, sortable_treks):
    # A filter still applies, and the result is ordered by the sort option.
    slugs = _slugs(client.get("/api/v1/treks?max_price=2500&sort=price_desc"))
    assert slugs == ["trek-c", "trek-b"]


def test_invalid_sort_is_rejected(client, sortable_treks):
    response = client.get("/api/v1/treks?sort=cheapest")
    assert response.status_code == 422
