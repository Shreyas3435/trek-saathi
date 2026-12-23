"""Business logic for booking details: who may see a booking, what parts of it
they may see, and saving/deleting the trekker-entered details.

All disclosure decisions are made here on the server. Fields a viewer may not
see are set to None before the response model is built, so hidden values never
reach the browser.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session, joinedload

from app.models.models import (
    Booking,
    BookingDetails,
    BookingStatus,
    OrganizerProfile,
    Trek,
    User,
    UserRole,
    VerificationStatus,
)
from app.schemas.booking import (
    BookingDetailOut,
    BookingDetailsData,
    BookingDetailsInput,
    DetailsState,
    OrganizerContactOut,
    TrekkerContactOut,
)

# Days after a trek ends during which a verified organizer may still see the
# participant list and emergency contact.
DISCLOSURE_WINDOW_DAYS = 7


class BookingNotVisibleError(Exception):
    """The current user may not see this booking (or it does not exist). The
    route turns this into a 404 so booking ids cannot be probed."""


class BookingClosedError(Exception):
    """Details cannot be written because the booking is rejected or cancelled."""


def _trek_window_end(trek: Trek) -> datetime:
    return trek.trek_date + timedelta(days=trek.duration_days + DISCLOSURE_WINDOW_DAYS)


def _organizer_profile_for(db: Session, user: User) -> OrganizerProfile | None:
    if user.role != UserRole.ORGANIZER:
        return None
    return db.query(OrganizerProfile).filter(OrganizerProfile.user_id == user.id).first()


def _load_booking(db: Session, booking_id: str) -> Booking | None:
    return (
        db.query(Booking)
        .options(
            joinedload(Booking.trek).joinedload(Trek.organizer),
            joinedload(Booking.trek).joinedload(Trek.destination),
            joinedload(Booking.user),
            joinedload(Booking.details),
        )
        .filter(Booking.id == booking_id)
        .first()
    )


def resolve_viewer(db: Session, booking: Booking, user: User) -> str:
    """Return 'trekker' if the user owns the booking, 'organizer' if the user
    runs the booking's trek, else raise BookingNotVisibleError."""
    if booking.user_id == user.id:
        return "trekker"
    profile = _organizer_profile_for(db, user)
    if profile is not None and booking.trek.organizer_id == profile.id:
        return "organizer"
    raise BookingNotVisibleError()


def get_booking_for_viewer(db: Session, booking_id: str, user: User) -> tuple[Booking, str]:
    """Load a booking and the viewer's relationship to it. A missing booking and
    a booking the user may not see both raise BookingNotVisibleError, so the
    route returns the same 404 for both."""
    booking = _load_booking(db, booking_id)
    if booking is None:
        raise BookingNotVisibleError()
    role = resolve_viewer(db, booking, user)
    return booking, role


def details_state(
    booking: Booking,
    details: BookingDetails | None,
    organizer_verified: bool,
    now: datetime,
) -> DetailsState:
    """Why the participant list / emergency contact are or are not disclosed to
    the organizer. The three rules: confirmed, verified, and within the window."""
    if booking.status in (BookingStatus.REJECTED, BookingStatus.CANCELLED):
        return "closed"
    if details is None:
        return "missing"
    if booking.status != BookingStatus.CONFIRMED:
        return "not_confirmed"
    if not organizer_verified:
        return "organizer_not_verified"
    if now > _trek_window_end(booking.trek):
        return "window_ended"
    return "ready"


def build_detail_out(
    booking: Booking,
    viewer_role: str,
    now: datetime | None = None,
) -> BookingDetailOut:
    now = now or datetime.now(timezone.utc)
    organizer = booking.trek.organizer
    organizer_verified = organizer.verification_status == VerificationStatus.VERIFIED
    details = booking.details
    state = details_state(booking, details, organizer_verified, now)

    active = booking.status in (BookingStatus.PENDING, BookingStatus.CONFIRMED)

    # Trekker contact (name, email, phone).
    if viewer_role == "trekker":
        trekker = TrekkerContactOut(
            full_name=booking.user.full_name,
            email=booking.user.email,
            phone_number=booking.user.phone_number,
        )
        booking_contact_phone = booking.contact_phone
    else:  # organizer: email and phone only while pending or confirmed
        trekker = TrekkerContactOut(
            full_name=booking.user.full_name,
            email=booking.user.email if active else None,
            phone_number=booking.user.phone_number if active else None,
        )
        booking_contact_phone = booking.contact_phone if active else None

    # Organizer contact: own details for the organizer; for the trekker only
    # once the booking is confirmed.
    if viewer_role == "organizer":
        organizer_contact: OrganizerContactOut | None = OrganizerContactOut(
            email=organizer.contact_email,
            phone=organizer.contact_phone,
        )
    elif booking.status == BookingStatus.CONFIRMED:
        organizer_contact = OrganizerContactOut(
            email=organizer.contact_email,
            phone=organizer.contact_phone,
        )
    else:
        organizer_contact = None

    # Participant list and emergency contact.
    if viewer_role == "trekker":
        show_details = details is not None
    else:  # organizer: only when all three rules hold
        show_details = state == "ready"
    details_out = BookingDetailsData.model_validate(details) if (show_details and details is not None) else None

    return BookingDetailOut(
        id=booking.id,
        user_id=booking.user_id,
        trek_id=booking.trek_id,
        num_participants=booking.num_participants,
        pickup_location=booking.pickup_location,
        special_requests=booking.special_requests,
        contact_phone=booking_contact_phone,
        status=booking.status,
        created_at=booking.created_at,
        updated_at=booking.updated_at,
        trek=booking.trek,
        organizer_contact=organizer_contact,
        trekker=trekker,
        details=details_out,
        details_state=state,
    )


def save_details(db: Session, booking: Booking, payload: BookingDetailsInput) -> Booking:
    """Create or replace a booking's details. Locks the booking row (Postgres)
    and re-reads its status so a save cannot land after a rejection."""
    # Lock only the bookings row; the loaded booking has an outer join to
    # details, which Postgres refuses to lock without of=.
    db.query(Booking).filter(Booking.id == booking.id).with_for_update(of=Booking).first()
    db.refresh(booking)

    if booking.status in (BookingStatus.REJECTED, BookingStatus.CANCELLED):
        raise BookingClosedError()

    participants = [p.model_dump() for p in payload.participants]
    details = booking.details
    if details is None:
        details = BookingDetails(booking_id=booking.id)
        db.add(details)
    details.participants = participants
    details.emergency_contact_name = payload.emergency_contact_name
    details.emergency_contact_phone = payload.emergency_contact_phone

    db.commit()
    db.refresh(booking)
    return booking


def delete_details(db: Session, booking: Booking) -> None:
    """Remove a booking's details. A no-op (still 204) when there are none."""
    db.query(BookingDetails).filter(BookingDetails.booking_id == booking.id).delete(
        synchronize_session=False
    )
    db.commit()
