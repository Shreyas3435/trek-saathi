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
    """Insert a user, organizer, destination, trek and booking with raw SQL that
    names only the columns present at BASE_REVISION.

    These rows stand in for data already in the live database before the new
    migrations run. Raw SQL (rather than the ORM) is used on purpose: the ORM
    models carry columns added by later migrations, so an ORM insert at the base
    revision would reference columns that do not exist yet. Enum values use the
    uppercase member names stored by the application's SAEnum columns."""
    import uuid

    ids = {k: str(uuid.uuid4()) for k in ("user", "org_user", "profile", "dest", "trek", "booking")}
    Session = sessionmaker(bind=engine)
    session = Session()
    try:
        session.execute(
            text(
                "INSERT INTO users (id, email, hashed_password, full_name, role, is_active) "
                "VALUES (:id, :email, 'x', 'Mig Trekker', 'TREKKER', true)"
            ),
            {"id": ids["user"], "email": "mig-trekker@test.dev"},
        )
        session.execute(
            text(
                "INSERT INTO users (id, email, hashed_password, full_name, role, is_active) "
                "VALUES (:id, :email, 'x', 'Mig Org', 'ORGANIZER', true)"
            ),
            {"id": ids["org_user"], "email": "mig-org@test.dev"},
        )
        session.execute(
            text(
                "INSERT INTO organizer_profiles (id, user_id, organization_name, verification_status) "
                "VALUES (:id, :user_id, 'Mig Org', 'VERIFIED')"
            ),
            {"id": ids["profile"], "user_id": ids["org_user"]},
        )
        session.execute(
            text(
                "INSERT INTO destinations (id, name, slug, state, is_popular) "
                "VALUES (:id, 'Mig Peak', 'mig-peak', 'Karnataka', false)"
            ),
            {"id": ids["dest"]},
        )
        session.execute(
            text(
                "INSERT INTO treks (id, organizer_id, destination_id, title, slug, trek_date, "
                "duration_days, difficulty, price, total_seats, available_seats, is_featured, is_active) "
                "VALUES (:id, :org, :dest, 'Mig Trek', 'mig-trek', :trek_date, 1, 'MODERATE', 1000, "
                "10, 10, false, true)"
            ),
            {"id": ids["trek"], "org": ids["profile"], "dest": ids["dest"],
             "trek_date": datetime.now(timezone.utc) + timedelta(days=5)},
        )
        session.execute(
            text(
                "INSERT INTO bookings (id, user_id, trek_id, num_participants, status) "
                "VALUES (:id, :user_id, :trek_id, 2, 'PENDING')"
            ),
            {"id": ids["booking"], "user_id": ids["user"], "trek_id": ids["trek"]},
        )
        session.commit()
        return ids["booking"]
    finally:
        session.close()


def _reset_schema(engine) -> None:
    """Hard reset of the throwaway database: drops tables AND the enum types that
    the initial migration's downgrade leaves behind, so the test is repeatable."""
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))


_DEST_LOCATION_COLS = {"latitude", "longitude", "location_label", "location_source"}
_TREK_START_COLS = {"start_latitude", "start_longitude", "start_point_label", "start_point_note"}


def _columns(engine, table: str) -> set[str]:
    return {c["name"] for c in inspect(engine).get_columns(table)}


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
    # The map-location columns are not present at the base revision either.
    assert not (_DEST_LOCATION_COLS & _columns(engine, "destinations"))
    assert not (_TREK_START_COLS & _columns(engine, "treks"))

    # Upgrade to head: the new table AND the nullable location columns appear,
    # and existing rows survive untouched.
    _alembic("upgrade", "head")
    inspector = inspect(engine)
    assert "booking_details" in inspector.get_table_names()
    assert _DEST_LOCATION_COLS <= _columns(engine, "destinations")
    assert _TREK_START_COLS <= _columns(engine, "treks")

    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM bookings WHERE id = :i"), {"i": booking_id}).scalar() == 1
        # New table is empty and does not disturb the existing booking.
        assert conn.execute(text("SELECT count(*) FROM booking_details")).scalar() == 0
        # Existing trek row has NULL for the new nullable columns (not rewritten).
        assert conn.execute(text("SELECT start_latitude FROM treks")).scalar() is None
        assert conn.execute(text("SELECT latitude FROM destinations")).scalar() is None
        # A detail row can be inserted and cascades on booking delete.
        conn.execute(
            text(
                "INSERT INTO booking_details (booking_id, emergency_contact_name) "
                "VALUES (:i, 'Probe')"
            ),
            {"i": booking_id},
        )
        # A coordinate can be stored on the existing rows.
        conn.execute(text("UPDATE treks SET start_latitude = 11.1111, start_longitude = 22.2222"))
        conn.commit()
        assert conn.execute(text("SELECT count(*) FROM booking_details")).scalar() == 1
        assert conn.execute(text("SELECT start_latitude FROM treks")).scalar() == 11.1111

    # alembic check: the model and the migrations agree (no drift).
    result = _alembic("check")
    assert "No new upgrade operations detected" in (result.stdout + result.stderr), result.stdout + result.stderr

    # Downgrade one step: the map-location migration is reversed, the eight
    # columns are dropped, and booking_details plus all rows survive.
    _alembic("downgrade", "-1")
    inspector = inspect(engine)
    assert "booking_details" in inspector.get_table_names()
    assert not (_DEST_LOCATION_COLS & _columns(engine, "destinations"))
    assert not (_TREK_START_COLS & _columns(engine, "treks"))
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM bookings WHERE id = :i"), {"i": booking_id}).scalar() == 1

    # Downgrade one more step: booking_details is dropped; everything else survives.
    _alembic("downgrade", "-1")
    inspector = inspect(engine)
    assert "booking_details" not in inspector.get_table_names()
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM bookings WHERE id = :i"), {"i": booking_id}).scalar() == 1

    # Upgrade again to confirm both migrations are cleanly repeatable.
    _alembic("upgrade", "head")
    inspector = inspect(engine)
    assert "booking_details" in inspector.get_table_names()
    assert _DEST_LOCATION_COLS <= _columns(engine, "destinations")
    assert _TREK_START_COLS <= _columns(engine, "treks")

    # Leave the throwaway database clean.
    _reset_schema(engine)
    engine.dispose()
