from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.core.deps import get_current_user, require_role
from app.db.session import get_db
from app.models.models import Booking, BookingStatus, OrganizerProfile, Trek, User, UserRole
from app.schemas.booking import (
    BookingCreate,
    BookingDetailOut,
    BookingDetailsInput,
    BookingOut,
    BookingStatusUpdate,
    BookingWithTrek,
    OrganizerBookingRequestOut,
)
from app.services import booking_details_service, booking_service

router = APIRouter()


@router.post("", response_model=BookingWithTrek, status_code=status.HTTP_201_CREATED)
def create_booking(
    payload: BookingCreate,
    current_user: User = Depends(require_role(UserRole.TREKKER)),
    db: Session = Depends(get_db),
) -> Booking:
    try:
        booking = booking_service.create_booking_request(db, current_user.id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return (
        db.query(Booking)
        .options(joinedload(Booking.trek))
        .filter(Booking.id == booking.id)
        .first()
    )


@router.get("/my-bookings", response_model=list[BookingWithTrek])
def get_my_bookings(
    current_user: User = Depends(require_role(UserRole.TREKKER)),
    db: Session = Depends(get_db),
) -> list[Booking]:
    return (
        db.query(Booking)
        .options(joinedload(Booking.trek))
        .filter(Booking.user_id == current_user.id)
        .order_by(Booking.created_at.desc())
        .all()
    )


@router.get("/organizer/requests", response_model=list[OrganizerBookingRequestOut])
def get_organizer_booking_requests(
    current_user: User = Depends(require_role(UserRole.ORGANIZER)),
    db: Session = Depends(get_db),
) -> list[OrganizerBookingRequestOut]:
    organizer_profile = db.query(OrganizerProfile).filter(OrganizerProfile.user_id == current_user.id).first()
    if organizer_profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organizer profile not found")

    bookings = (
        db.query(Booking)
        .join(Trek, Booking.trek_id == Trek.id)
        .options(joinedload(Booking.user), joinedload(Booking.trek))
        .filter(Trek.organizer_id == organizer_profile.id)
        .order_by(Booking.created_at.desc())
        .all()
    )

    results: list[OrganizerBookingRequestOut] = []
    for booking in bookings:
        active = booking.status in (BookingStatus.PENDING, BookingStatus.CONFIRMED)
        results.append(
            OrganizerBookingRequestOut(
                id=booking.id,
                user_id=booking.user_id,
                trek_id=booking.trek_id,
                num_participants=booking.num_participants,
                pickup_location=booking.pickup_location,
                special_requests=booking.special_requests,
                # Hide the trekker's contact phone once the booking is closed.
                contact_phone=booking.contact_phone if active else None,
                status=booking.status,
                created_at=booking.created_at,
                updated_at=booking.updated_at,
                user={
                    "id": booking.user.id,
                    "full_name": booking.user.full_name,
                    "email": booking.user.email if active else None,
                    "phone_number": booking.user.phone_number if active else None,
                },
                trek=booking.trek,
            )
        )
    return results


@router.get("/{booking_id}", response_model=BookingDetailOut)
def get_booking(
    booking_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BookingDetailOut:
    try:
        booking, viewer_role = booking_details_service.get_booking_for_viewer(db, booking_id, current_user)
    except booking_details_service.BookingNotVisibleError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found") from None
    return booking_details_service.build_detail_out(booking, viewer_role)


@router.put("/{booking_id}/details", response_model=BookingDetailOut)
def put_booking_details(
    booking_id: str,
    payload: BookingDetailsInput,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BookingDetailOut:
    try:
        booking, viewer_role = booking_details_service.get_booking_for_viewer(db, booking_id, current_user)
    except booking_details_service.BookingNotVisibleError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found") from None

    # Only the trekker who owns the booking may write its details; an organizer
    # of the trek can read it but not write (same 404 as any non-owner).
    if viewer_role != "trekker":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")

    if len(payload.participants) != booking.num_participants:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Expected exactly {booking.num_participants} participant(s).",
        )

    try:
        booking = booking_details_service.save_details(db, booking, payload)
    except booking_details_service.BookingClosedError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This booking is no longer open for changes.",
        ) from None

    return booking_details_service.build_detail_out(booking, viewer_role)


@router.delete("/{booking_id}/details", status_code=status.HTTP_204_NO_CONTENT)
def delete_booking_details(
    booking_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    try:
        booking, viewer_role = booking_details_service.get_booking_for_viewer(db, booking_id, current_user)
    except booking_details_service.BookingNotVisibleError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found") from None

    if viewer_role != "trekker":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")

    booking_details_service.delete_details(db, booking)


@router.patch("/{booking_id}/status", response_model=BookingOut)
def update_booking_status(
    booking_id: str,
    payload: BookingStatusUpdate,
    current_user: User = Depends(require_role(UserRole.ORGANIZER)),
    db: Session = Depends(get_db),
) -> Booking:
    booking = db.query(Booking).options(joinedload(Booking.trek)).filter(Booking.id == booking_id).first()
    if booking is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")

    organizer_profile = db.query(OrganizerProfile).filter(OrganizerProfile.user_id == current_user.id).first()
    if organizer_profile is None or booking.trek.organizer_id != organizer_profile.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not own this booking's trek")

    try:
        return booking_service.update_booking_status(db, booking, payload.status)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
