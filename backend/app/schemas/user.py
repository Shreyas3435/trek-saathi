from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from app.models.models import UserRole, VerificationStatus


class UserBase(BaseModel):
    email: EmailStr
    full_name: str
    phone_number: str | None = None


class UserCreate(UserBase):
    password: str = Field(min_length=8)
    # Self-service registration may only create trekker or organizer accounts.
    # Any other value (e.g. admin) is rejected with 422. Default is trekker.
    role: Literal[UserRole.TREKKER, UserRole.ORGANIZER] = UserRole.TREKKER


class UserUpdate(BaseModel):
    full_name: str | None = None
    phone_number: str | None = None
    profile_image_url: str | None = None


class UserOut(UserBase):
    id: str
    role: UserRole
    profile_image_url: str | None = None
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class OrganizerProfileBase(BaseModel):
    organization_name: str
    logo_url: str | None = None
    cover_image_url: str | None = None
    about: str | None = None
    website_url: str | None = None
    instagram_url: str | None = None
    contact_email: EmailStr | None = None
    contact_phone: str | None = None


class OrganizerProfileCreate(OrganizerProfileBase):
    pass


class OrganizerProfileUpdate(BaseModel):
    organization_name: str | None = None
    logo_url: str | None = None
    cover_image_url: str | None = None
    about: str | None = None
    website_url: str | None = None
    instagram_url: str | None = None
    contact_email: EmailStr | None = None
    contact_phone: str | None = None


class OrganizerProfileOut(OrganizerProfileBase):
    id: str
    user_id: str
    verification_status: VerificationStatus
    created_at: datetime

    model_config = {"from_attributes": True}


class OrganizerPublicOut(BaseModel):
    # Fields safe to show on pages that need no login. Written out on purpose
    # (not inherited), so a private field added to the profile base later is
    # never exposed here by accident. Contact email, contact phone and user_id
    # are intentionally omitted.
    id: str
    organization_name: str
    logo_url: str | None = None
    cover_image_url: str | None = None
    about: str | None = None
    website_url: str | None = None
    instagram_url: str | None = None
    verification_status: VerificationStatus
    created_at: datetime

    model_config = {"from_attributes": True}


class OrganizerProfileWithRelations(OrganizerProfileOut):
    user: UserOut

    model_config = {"from_attributes": True}


class UserWithRelations(UserOut):
    organizer_profile: OrganizerProfileOut | None = None

    model_config = {"from_attributes": True}


class OrganizerVerificationUpdate(BaseModel):
    verification_status: VerificationStatus
