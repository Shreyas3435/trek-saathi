from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.models import (
    Booking,
    BookingStatus,
    DifficultyLevel,
    Destination,
    OrganizerProfile,
    Trek,
    User,
    UserRole,
    VerificationStatus,
)


def auth_header(user: User) -> dict:
    """Authorization header for a user. The way to log in as someone in tests."""
    token = create_access_token(subject=user.id, role=user.role.value)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.fixture()
def sample_trek(db_session):
    organizer_user = User(
        email="organizer@test.dev",
        hashed_password="x",
        full_name="Test Organizer",
        role=UserRole.ORGANIZER,
    )
    trekker_user = User(
        email="trekker@test.dev",
        hashed_password="x",
        full_name="Test Trekker",
        role=UserRole.TREKKER,
    )
    db_session.add_all([organizer_user, trekker_user])
    db_session.flush()

    organizer_profile = OrganizerProfile(
        user_id=organizer_user.id,
        organization_name="Test Org",
        verification_status=VerificationStatus.VERIFIED,
    )
    destination = Destination(name="Test Peak", slug="test-peak")
    db_session.add_all([organizer_profile, destination])
    db_session.flush()

    trek = Trek(
        organizer_id=organizer_profile.id,
        destination_id=destination.id,
        title="Test Trek",
        slug="test-trek",
        trek_date=datetime.now(timezone.utc),
        duration_days=1,
        difficulty=DifficultyLevel.EASY,
        price=1000,
        total_seats=10,
        available_seats=10,
    )
    db_session.add(trek)
    db_session.flush()

    return {"trek": trek, "trekker": trekker_user, "organizer_user": organizer_user}


@pytest.fixture()
def world(db_session):
    """A richer fixture for the booking-details API: two trekkers, two
    organizers (organizer1 verified, organizer2 pending) with a trek each, and
    an admin. Builders let each test create the booking it needs.

    organizer1 also has a past trek, so the 7-day disclosure window can be
    tested through the API with the real clock."""
    now = datetime.now(timezone.utc)

    trekker1 = User(email="trekker1@test.dev", hashed_password="x", full_name="Trekker One",
                    phone_number="9000000001", role=UserRole.TREKKER)
    trekker2 = User(email="trekker2@test.dev", hashed_password="x", full_name="Trekker Two",
                    phone_number="9000000002", role=UserRole.TREKKER)
    organizer1_user = User(email="organizer1@test.dev", hashed_password="x", full_name="Organizer One",
                           phone_number="9000000011", role=UserRole.ORGANIZER)
    organizer2_user = User(email="organizer2@test.dev", hashed_password="x", full_name="Organizer Two",
                           phone_number="9000000012", role=UserRole.ORGANIZER)
    admin_user = User(email="admin@test.dev", hashed_password="x", full_name="Admin Person",
                      role=UserRole.ADMIN)
    db_session.add_all([trekker1, trekker2, organizer1_user, organizer2_user, admin_user])
    db_session.flush()

    org1 = OrganizerProfile(
        user_id=organizer1_user.id, organization_name="Verified Treks",
        contact_email="org1-contact@test.dev", contact_phone="9000000111",
        verification_status=VerificationStatus.VERIFIED,
    )
    org2 = OrganizerProfile(
        user_id=organizer2_user.id, organization_name="Pending Treks",
        contact_email="org2-contact@test.dev", contact_phone="9000000112",
        verification_status=VerificationStatus.PENDING,
    )
    destination = Destination(name="World Peak", slug="world-peak", state="Karnataka")
    db_session.add_all([org1, org2, destination])
    db_session.flush()

    def make_trek(organizer_profile, slug, trek_date=None, duration_days=1, total_seats=20):
        trek = Trek(
            organizer_id=organizer_profile.id, destination_id=destination.id,
            title=f"Trek {slug}", slug=slug,
            trek_date=trek_date or (now + timedelta(days=10)),
            duration_days=duration_days, difficulty=DifficultyLevel.MODERATE,
            price=1000, total_seats=total_seats, available_seats=total_seats,
        )
        db_session.add(trek)
        db_session.flush()
        return trek

    def make_booking(trekker, trek, status=BookingStatus.PENDING, num_participants=2,
                     with_details=False, contact_phone="9000000333"):
        booking = Booking(
            user_id=trekker.id, trek_id=trek.id, num_participants=num_participants,
            pickup_location="Main gate", contact_phone=contact_phone, status=status,
        )
        if status == BookingStatus.CONFIRMED:
            trek.available_seats -= num_participants
        db_session.add(booking)
        db_session.flush()
        if with_details:
            from app.models.models import BookingDetails
            details = BookingDetails(
                booking_id=booking.id,
                participants=[{"name": f"Person {i + 1}", "age": 30 + i} for i in range(num_participants)],
                emergency_contact_name="Emergency Person",
                emergency_contact_phone="9000000444",
            )
            db_session.add(details)
            db_session.flush()
        return booking

    db_session.commit()

    return {
        "now": now,
        "trekker1": trekker1,
        "trekker2": trekker2,
        "organizer1_user": organizer1_user,
        "organizer2_user": organizer2_user,
        "admin": admin_user,
        "org1": org1,
        "org2": org2,
        "destination": destination,
        "make_trek": make_trek,
        "make_booking": make_booking,
    }
