import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.models import BookingStatus
from app.schemas.trek import TrekOut, TrekWithRelations
from app.schemas.user import UserOut

_PHONE_RE = re.compile(r"^\+?\d{10,15}$")


def _normalize_phone(value: str) -> str:
    cleaned = value.replace(" ", "").replace("-", "")
    if not _PHONE_RE.match(cleaned):
        raise ValueError("Phone number must be 10 to 15 digits, optionally starting with +.")
    return cleaned


def _clean_name(value: str) -> str:
    cleaned = value.strip()
    if not 1 <= len(cleaned) <= 100:
        raise ValueError("Name must be 1 to 100 characters.")
    return cleaned


class BookingCreate(BaseModel):
    trek_id: str
    num_participants: int = Field(gt=0)
    pickup_location: str | None = None
    special_requests: str | None = None
    contact_phone: str | None = None


class BookingStatusUpdate(BaseModel):
    status: BookingStatus


class BookingOut(BaseModel):
    id: str
    user_id: str
    trek_id: str
    num_participants: int
    pickup_location: str | None = None
    special_requests: str | None = None
    contact_phone: str | None = None
    status: BookingStatus
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class BookingWithTrek(BookingOut):
    trek: TrekOut

    model_config = {"from_attributes": True}


class BookingWithUser(BookingOut):
    user: UserOut

    model_config = {"from_attributes": True}


class ReviewCreate(BaseModel):
    trek_id: str
    rating: int = Field(ge=1, le=5)
    comment: str | None = None


class ReviewResponseUpdate(BaseModel):
    organizer_response: str


class ReviewOut(BaseModel):
    id: str
    user_id: str
    trek_id: str
    rating: int
    comment: str | None = None
    organizer_response: str | None = None
    is_flagged: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class ReviewerOut(BaseModel):
    # Only the public identity of a reviewer. Account email, phone, role and
    # active state are intentionally omitted from review listings.
    id: str
    full_name: str

    model_config = {"from_attributes": True}


class ReviewWithUser(ReviewOut):
    user: ReviewerOut

    model_config = {"from_attributes": True}


class ReviewWithUserAndTrek(ReviewWithUser):
    trek: TrekOut

    model_config = {"from_attributes": True}


# --- Booking details (per-participant and emergency contact) ------------------

DetailsState = Literal[
    "missing",
    "ready",
    "not_confirmed",
    "organizer_not_verified",
    "window_ended",
    "closed",
]


class ParticipantIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    age: int

    @field_validator("name")
    @classmethod
    def _validate_name(cls, value: str) -> str:
        return _clean_name(value)

    @field_validator("age")
    @classmethod
    def _validate_age(cls, value: int) -> int:
        if not 1 <= value <= 120:
            raise ValueError("Age must be between 1 and 120.")
        return value


class BookingDetailsInput(BaseModel):
    # Unknown fields are rejected so a stale or malicious client cannot smuggle
    # extra data into the row.
    model_config = ConfigDict(extra="forbid")

    participants: list[ParticipantIn] = Field(min_length=1)
    emergency_contact_name: str
    emergency_contact_phone: str

    @field_validator("emergency_contact_name")
    @classmethod
    def _validate_contact_name(cls, value: str) -> str:
        return _clean_name(value)

    @field_validator("emergency_contact_phone")
    @classmethod
    def _validate_contact_phone(cls, value: str) -> str:
        return _normalize_phone(value)


class ParticipantOut(BaseModel):
    name: str
    age: int

    model_config = {"from_attributes": True}


class BookingDetailsData(BaseModel):
    participants: list[ParticipantOut]
    emergency_contact_name: str | None = None
    emergency_contact_phone: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}


class TrekkerContactOut(BaseModel):
    # email and phone_number are nulled server-side when the viewer may not see
    # them, so hidden values never reach the browser.
    full_name: str
    email: str | None = None
    phone_number: str | None = None


class OrganizerContactOut(BaseModel):
    email: str | None = None
    phone: str | None = None


class BookingDetailOut(BookingOut):
    trek: TrekWithRelations
    organizer_contact: OrganizerContactOut | None = None
    trekker: TrekkerContactOut
    details: BookingDetailsData | None = None
    details_state: DetailsState

    model_config = {"from_attributes": True}


class BookingRequestUserOut(BaseModel):
    # Trekker fields shown to an organizer in their request list. email and
    # phone_number are nulled for rejected/cancelled bookings.
    id: str
    full_name: str
    email: str | None = None
    phone_number: str | None = None

    model_config = {"from_attributes": True}


class OrganizerBookingRequestOut(BookingOut):
    user: BookingRequestUserOut
    trek: TrekOut

    model_config = {"from_attributes": True}


class WishlistItemOut(BaseModel):
    id: str
    user_id: str
    trek_id: str
    created_at: datetime

    model_config = {"from_attributes": True}


class WishlistItemWithTrek(WishlistItemOut):
    trek: TrekOut

    model_config = {"from_attributes": True}
