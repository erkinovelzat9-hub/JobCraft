from datetime import date
from typing import Annotated, Optional

from pydantic import AfterValidator, EmailStr, Field, HttpUrl, field_validator

from app.enums import ContactsVisibility
from app.schemas.auth import normalize_phone
from app.schemas.common import ORM, DirectoryItem, LongText, ShortText, _strip

Name = Annotated[str, Field(min_length=1, max_length=100), AfterValidator(lambda v: v.strip())]


class JobSeekerIn(ORM):
    last_name: Name
    first_name: Name
    middle_name: Annotated[Optional[str], Field(max_length=100), AfterValidator(_strip)] = None
    birth_date: Optional[date] = None
    city_id: Optional[int] = None
    contact_email: Optional[EmailStr] = None
    contact_phone: Optional[str] = Field(default=None, max_length=32)
    contacts_visibility: ContactsVisibility = ContactsVisibility.ON_RESPONSE

    @field_validator("contact_phone")
    @classmethod
    def _phone(cls, v):
        return normalize_phone(v) if v and v.strip() else None

    @field_validator("birth_date")
    @classmethod
    def _birth(cls, v):
        if v and not (date(1900, 1, 1) <= v <= date.today()):
            raise ValueError("Некорректная дата рождения")
        return v


class JobSeekerOut(ORM):
    id: int
    last_name: str
    first_name: str
    middle_name: Optional[str]
    birth_date: Optional[date]
    city: Optional[DirectoryItem]
    photo_url: Optional[str]
    contact_email: Optional[str]
    contact_phone: Optional[str]
    contacts_visibility: str


class EmployerIn(ORM):
    company_name: Annotated[str, Field(min_length=1, max_length=150), AfterValidator(lambda v: v.strip())]
    description: LongText = None
    website: Optional[HttpUrl] = None
    city_id: Optional[int] = None
    industry_id: Optional[int] = None

    @field_validator("website", mode="before")
    @classmethod
    def _website(cls, v):
        if isinstance(v, str):
            v = v.strip()
            if not v:
                return None
            if "://" not in v:
                v = "https://" + v
        return v


class EmployerOut(ORM):
    id: int
    company_name: str
    description: Optional[str]
    logo_url: Optional[str]
    website: ShortText
    city: Optional[DirectoryItem]
    industry: Optional[DirectoryItem]
