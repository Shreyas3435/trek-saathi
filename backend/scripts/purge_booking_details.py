"""Delete booking details whose disclosure window has ended.

Details are hidden from organizers once the trek's window passes
(trek_date + duration_days + 7 days), but the rows stay in the database until
something removes them. This script does that removal. It is NOT wired to run
automatically anywhere yet; the owner decides when and how to schedule it.

Usage (from backend/, with the venv active):

    python -m scripts.purge_booking_details            # dry run: prints a count
    python -m scripts.purge_booking_details --apply    # actually delete
"""
import argparse
from datetime import datetime, timedelta, timezone

from app.db.session import SessionLocal
from app.models.models import Booking, BookingDetails, Trek
from app.services.booking_details_service import DISCLOSURE_WINDOW_DAYS


def _expired_booking_ids(db) -> list[str]:
    now = datetime.now(timezone.utc)
    rows = (
        db.query(BookingDetails.booking_id, Trek.trek_date, Trek.duration_days)
        .join(Booking, BookingDetails.booking_id == Booking.id)
        .join(Trek, Booking.trek_id == Trek.id)
        .all()
    )
    expired = []
    for booking_id, trek_date, duration_days in rows:
        window_end = trek_date + timedelta(days=duration_days + DISCLOSURE_WINDOW_DAYS)
        if now > window_end:
            expired.append(booking_id)
    return expired


def run(apply: bool) -> None:
    db = SessionLocal()
    try:
        expired = _expired_booking_ids(db)
        print(f"{len(expired)} booking detail row(s) past the {DISCLOSURE_WINDOW_DAYS}-day window.")
        if not apply:
            print("Dry run. Re-run with --apply to delete them.")
            return
        if expired:
            db.query(BookingDetails).filter(BookingDetails.booking_id.in_(expired)).delete(
                synchronize_session=False
            )
            db.commit()
        print(f"Deleted {len(expired)} row(s).")
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Actually delete (default is a dry run).")
    args = parser.parse_args()
    run(args.apply)
