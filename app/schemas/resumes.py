from datetime import date, datetime
from typing import Annotated, Optional

from pydantic import AfterValidator, BaseModel, Field, model_validator

from app.schemas.common import (
    ORM,
    DirectoryItem,
    LongText,
    Money,
    OptCurrency,
    OptEmployment,
    OptExperience,
    OptSchedule,
    SkillList,
    SkillNames,
    _strip,
)

Req150 = Annotated[str, Field(min_length=1, max_length=150), AfterValidator(lambda v: v.strip())]
Opt200 = Annotated[Optional[str], Field(max_length=200), AfterValidator(_strip)]


class ExperienceIn(BaseModel):
    company: Req150
    position: Req150
    start_date: date
    end_date: Optional[date] = None
    description: LongText = None

    @model_validator(mode="after")
    def _dates(self):
        if self.start_date > date.today():
            raise ValueError("Дата начала работы не может быть в будущем")
        if self.end_date and self.end_date < self.start_date:
            raise ValueError("Дата окончания работы раньше даты начала")
        return self


class ExperienceOut(ExperienceIn, ORM):
    id: int


class EducationIn(BaseModel):
    institution: Annotated[str, Field(min_length=1, max_length=200), AfterValidator(lambda v: v.strip())]
    specialty: Opt200 = None
    degree: Annotated[Optional[str], Field(max_length=100), AfterValidator(_strip)] = None
    graduation_year: Optional[int] = Field(default=None, ge=1950, le=2100)


class EducationOut(EducationIn, ORM):
    id: int


class ResumeIn(BaseModel):
    desired_position: Req150
    desired_salary: Money = None
    currency: OptCurrency = None
    city_id: Optional[int] = None
    industry_id: Optional[int] = None
    schedule: OptSchedule = None
    employment_type: OptEmployment = None
    experience_level: OptExperience = None
    about: LongText = None
    skills: SkillList = []
    experiences: list[ExperienceIn] = Field(default=[], max_length=20)
    educations: list[EducationIn] = Field(default=[], max_length=10)

    @model_validator(mode="after")
    def _currency(self):
        if self.desired_salary is not None and self.currency is None:
            raise ValueError("Укажите валюту зарплаты")
        return self


class Contacts(BaseModel):
    email: Optional[str] = None
    phone: Optional[str] = None


class SeekerBrief(ORM):
    id: int
    last_name: str
    first_name: str
    middle_name: Optional[str]
    photo_url: Optional[str]
    birth_date: Optional[date]


class ResumeOut(ORM):
    id: int
    desired_position: str
    desired_salary: Optional[float]
    currency: Optional[str]
    city: Optional[DirectoryItem]
    industry: Optional[DirectoryItem]
    schedule: Optional[str]
    employment_type: Optional[str]
    experience_level: Optional[str]
    about: Optional[str]
    status: str
    rejection_reason: Optional[str]
    created_at: datetime
    updated_at: datetime
    published_at: Optional[datetime]
    skills: SkillNames = []
    experiences: list[ExperienceOut] = []
    educations: list[EducationOut] = []
    job_seeker: SeekerBrief
    # Контакты заполняются, только если у смотрящего есть право их видеть.
    contacts: Optional[Contacts] = None
    contacts_hidden_reason: Optional[str] = None
    is_owner: bool = False
    is_favorite: bool = False


class ResumeListItem(ORM):
    id: int
    desired_position: str
    desired_salary: Optional[float]
    currency: Optional[str]
    city: Optional[DirectoryItem]
    schedule: Optional[str]
    employment_type: Optional[str]
    experience_level: Optional[str]
    status: str
    rejection_reason: Optional[str]
    updated_at: datetime
    published_at: Optional[datetime]
    skills: SkillNames = []
    job_seeker: SeekerBrief
    is_favorite: bool = False
