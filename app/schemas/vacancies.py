from datetime import datetime
from typing import Annotated, Optional

from pydantic import AfterValidator, BaseModel, Field, model_validator

from app.schemas.common import (
    ORM,
    DirectoryItem,
    Money,
    OptCurrency,
    OptEmployment,
    OptExperience,
    OptSchedule,
    SkillList,
    SkillNames,
)


class VacancyIn(BaseModel):
    title: Annotated[str, Field(min_length=1, max_length=150), AfterValidator(lambda v: v.strip())]
    city_id: Optional[int] = None
    industry_id: Optional[int] = None
    salary_min: Money = None
    salary_max: Money = None
    currency: OptCurrency = None
    schedule: OptSchedule = None
    employment_type: OptEmployment = None
    required_experience: OptExperience = None
    description: Annotated[str, Field(min_length=10, max_length=20000)]
    skills: SkillList = []

    @model_validator(mode="after")
    def _salary(self):
        if self.salary_min is not None and self.salary_max is not None and self.salary_min > self.salary_max:
            raise ValueError("Минимальная зарплата больше максимальной")
        if (self.salary_min is not None or self.salary_max is not None) and self.currency is None:
            raise ValueError("Укажите валюту зарплаты")
        return self


class EmployerBrief(ORM):
    id: int
    company_name: str
    logo_url: Optional[str]


class VacancyOut(ORM):
    id: int
    title: str
    city: Optional[DirectoryItem]
    industry: Optional[DirectoryItem]
    salary_min: Optional[float]
    salary_max: Optional[float]
    currency: Optional[str]
    schedule: Optional[str]
    employment_type: Optional[str]
    required_experience: Optional[str]
    description: str
    status: str
    rejection_reason: Optional[str]
    created_at: datetime
    updated_at: datetime
    published_at: Optional[datetime]
    skills: SkillNames = []
    employer: EmployerBrief
    is_owner: bool = False
    is_favorite: bool = False
    my_response_status: Optional[str] = None
    responses_count: Optional[int] = None


class VacancyListItem(ORM):
    id: int
    title: str
    city: Optional[DirectoryItem]
    salary_min: Optional[float]
    salary_max: Optional[float]
    currency: Optional[str]
    schedule: Optional[str]
    employment_type: Optional[str]
    required_experience: Optional[str]
    status: str
    rejection_reason: Optional[str]
    created_at: datetime
    published_at: Optional[datetime]
    skills: SkillNames = []
    employer: EmployerBrief
    is_favorite: bool = False
    responses_count: Optional[int] = None


class RejectIn(BaseModel):
    reason: Annotated[str, Field(min_length=3, max_length=2000), AfterValidator(lambda v: v.strip())]
