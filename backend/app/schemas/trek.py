import math
from datetime import datetime

from pydantic import BaseModel, Field, model_validator

from app.models.models import DifficultyLevel
from app.schemas.user import OrganizerPublicOut


def _validate_coordinate_pair(latitude: float | None, longitude: float | None) -> None:
    """Shared rule for every coordinate pair we accept. Latitude and longitude
    come together or not at all; both must be finite and in range; and (0, 0) is
    rejected as an obvious placeholder. We never invent or guess a coordinate, so
    anything that does not clearly describe a real point is refused here."""
    if (latitude is None) != (longitude is None):
        raise ValueError("Latitude and longitude must be provided together, or both left empty.")
    if latitude is None:
        return
    for value in (latitude, longitude):
        if not math.isfinite(value):
            raise ValueError("Coordinates must be finite numbers.")
    if not -90 <= latitude <= 90:
        raise ValueError("Latitude must be between -90 and 90.")
    if not -180 <= longitude <= 180:
        raise ValueError("Longitude must be between -180 and 180.")
    if latitude == 0 and longitude == 0:
        raise ValueError("(0, 0) is not a valid location.")


class DestinationOut(BaseModel):
    id: str
    name: str
    slug: str
    state: str
    description: str | None = None
    cover_image_url: str | None = None
    is_popular: bool
    # Optional general-location point (nullable), meant to be public.
    latitude: float | None = None
    longitude: float | None = None
    location_label: str | None = None
    location_source: str | None = None

    model_config = {"from_attributes": True}


class DestinationLocationUpdate(BaseModel):
    """Admin-only update for a destination's general location. A label and a
    source are required when a point is given; sending nulls clears the point."""

    latitude: float | None = None
    longitude: float | None = None
    location_label: str | None = None
    location_source: str | None = None

    @model_validator(mode="after")
    def _validate(self) -> "DestinationLocationUpdate":
        _validate_coordinate_pair(self.latitude, self.longitude)
        if self.latitude is not None:
            if not (self.location_label and self.location_label.strip()):
                raise ValueError("A label is required when a location is given.")
            if not (self.location_source and self.location_source.strip()):
                raise ValueError("A source is required when a location is given.")
        else:
            # Clearing the point also clears its label and source.
            self.location_label = None
            self.location_source = None
        return self


class TrekBase(BaseModel):
    title: str
    destination_id: str
    trek_date: datetime
    duration_days: int = Field(gt=0)
    difficulty: DifficultyLevel
    price: float = Field(ge=0)
    total_seats: int = Field(gt=0)
    pickup_locations: str | None = None
    itinerary: str | None = None
    inclusions: str | None = None
    exclusions: str | None = None
    things_to_carry: str | None = None
    cover_image_url: str | None = None
    gallery_image_urls: str | None = None
    is_featured: bool = False
    is_active: bool = True
    # Optional starting point entered by the organizer. Nullable; a label is
    # required when a point is given.
    start_latitude: float | None = None
    start_longitude: float | None = None
    start_point_label: str | None = None
    start_point_note: str | None = None


def _validate_start_point(
    latitude: float | None,
    longitude: float | None,
    label: str | None,
) -> None:
    _validate_coordinate_pair(latitude, longitude)
    if latitude is not None and not (label and label.strip()):
        raise ValueError("A label is required when a start point is given.")


class TrekCreate(TrekBase):
    slug: str

    @model_validator(mode="after")
    def _validate_point(self) -> "TrekCreate":
        _validate_start_point(self.start_latitude, self.start_longitude, self.start_point_label)
        return self


class TrekUpdate(BaseModel):
    title: str | None = None
    destination_id: str | None = None
    trek_date: datetime | None = None
    duration_days: int | None = Field(default=None, gt=0)
    difficulty: DifficultyLevel | None = None
    price: float | None = Field(default=None, ge=0)
    total_seats: int | None = Field(default=None, gt=0)
    available_seats: int | None = Field(default=None, ge=0)
    pickup_locations: str | None = None
    itinerary: str | None = None
    inclusions: str | None = None
    exclusions: str | None = None
    things_to_carry: str | None = None
    cover_image_url: str | None = None
    gallery_image_urls: str | None = None
    is_featured: bool | None = None
    is_active: bool | None = None
    start_latitude: float | None = None
    start_longitude: float | None = None
    start_point_label: str | None = None
    start_point_note: str | None = None

    @model_validator(mode="after")
    def _validate_point(self) -> "TrekUpdate":
        _validate_start_point(self.start_latitude, self.start_longitude, self.start_point_label)
        return self


class TrekOut(TrekBase):
    id: str
    organizer_id: str
    slug: str
    available_seats: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TrekWithRelations(TrekOut):
    organizer: OrganizerPublicOut
    destination: DestinationOut

    model_config = {"from_attributes": True}
