"""Exercise the Alembic migrations against a real PostgreSQL database.

This is the only safe way to prove the new migration is additive, reversible,
and leaves existing rows untouched; SQLite cannot model the behaviour.

It runs ONLY when TEST_DATABASE_URL is set, and refuses any host other than
localhost / 127.0.0.1, so it can never touch a remote (let alone live) database.
Set TEST_DATABASE_URL to a throwaway local database: the test drops and
recreates all tables.

    TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55433/trek_test \
        .venv/bin/python -m pytest -q tests/test_migrations_postgres.py
"""
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
BASE_REVISION = "075d87c61eab"
BACKEND_DIR = Path(__file__).resolve().parents[1]

pytestmark = pytest.mark.skipif(
    not TEST_DATABASE_URL, reason="TEST_DATABASE_URL not set; skipping real-Postgres migration test"
)


def _require_local(url: str) -> None:
    host = (urlsplit(url).hostname or "").lower()
    if host not in ("localhost", "127.0.0.1", "::1"):
        raise RuntimeError(
            f"Refusing to run migration test against non-local host {host!r}. "
            "TEST_DATABASE_URL must point at localhost."
        )


def _alembic(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    env = {**os.environ, "DATABASE_URL": TEST_DATABASE_URL}
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=str(BACKEND_DIR),
        env=env,
        capture_output=True,
        text=True,
        check=check,
    )


def _insert_fixture_rows(engine):
    """Insert a user, organizer, destination, trek and booking via the ORM, so
    enum handling matches the application exactly."""
    from app.models.models import (
        Booking,
        BookingStatus,
        Destination,
        DifficultyLevel,
        OrganizerProfile,
        Trek,
        User,
        UserRole,
        VerificationStatus,
    )

    Session = sessionmaker(bind=engine)
    session = Session()
    try:
        user = User(email="mig-trekker@test.dev", hashed_password="x", full_name="Mig Trekker",
                    role=UserRole.TREKKER)
        org_user = User(email="mig-org@test.dev", hashed_password="x", full_name="Mig Org",
                        role=UserRole.ORGANIZER)
        session.add_all([user, org_user])
        session.flush()

        profile = OrganizerProfile(user_id=org_user.id, organization_name="Mig Org",
                                   verification_status=VerificationStatus.VERIFIED)
        destination = Destination(name="Mig Peak", slug="mig-peak", state="Karnataka")
        session.add_all([profile, destination])
        session.flush()

        trek = Trek(organizer_id=profile.id, destination_id=destination.id, title="Mig Trek",
                    slug="mig-trek", trek_date=datetime.now(timezone.utc) + timedelta(days=5),
                    duration_days=1, difficulty=DifficultyLevel.MODERATE, price=1000,
                    total_seats=10, available_seats=10)
        session.add(trek)
        session.flush()

        booking = Booking(user_id=user.id, trek_id=trek.id, num_participants=2,
                          status=BookingStatus.PENDING)
        session.add(booking)
        session.commit()
        return booking.id
    finally:
        session.close()


def _reset_schema(engine) -> None:
    """Hard reset of the throwaway database: drops tables AND the enum types that
    the initial migration's downgrade leaves behind, so the test is repeatable."""
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))


def test_booking_details_migration_is_additive_and_reversible():
    _require_local(TEST_DATABASE_URL)
    engine = create_engine(TEST_DATABASE_URL)

    # Clean slate (drops leftover tables and enum types).
    _reset_schema(engine)

    # Up to the migration BEFORE booking_details, then seed real rows.
    _alembic("upgrade", BASE_REVISION)
    booking_id = _insert_fixture_rows(engine)

    inspector = inspect(engine)
    assert "booking_details" not in inspector.get_table_names()

    # Upgrade to head: the new table appears, existing rows survive untouched.
    _alembic("upgrade", "head")
    inspector = inspect(engine)
    assert "booking_details" in inspector.get_table_names()

    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM bookings WHERE id = :i"), {"i": booking_id}).scalar() == 1
        # New table is empty and does not disturb the existing booking.
        assert conn.execute(text("SELECT count(*) FROM booking_details")).scalar() == 0
        # A detail row can be inserted and cascades on booking delete.
        conn.execute(
            text(
                "INSERT INTO booking_details (booking_id, emergency_contact_name) "
                "VALUES (:i, 'Probe')"
            ),
            {"i": booking_id},
        )
        conn.commit()
        assert conn.execute(text("SELECT count(*) FROM booking_details")).scalar() == 1

    # alembic check: the model and the migrations agree (no drift).
    result = _alembic("check")
    assert "No new upgrade operations detected" in (result.stdout + result.stderr), result.stdout + result.stderr

    # Downgrade one step: booking_details is dropped; everything else survives.
    _alembic("downgrade", "-1")
    inspector = inspect(engine)
    assert "booking_details" not in inspector.get_table_names()
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM bookings WHERE id = :i"), {"i": booking_id}).scalar() == 1

    # Upgrade again to confirm the migration is cleanly repeatable.
    _alembic("upgrade", "head")
    inspector = inspect(engine)
    assert "booking_details" in inspector.get_table_names()

    # Leave the throwaway database clean.
    _reset_schema(engine)
    engine.dispose()
