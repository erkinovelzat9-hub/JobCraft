from datetime import datetime
from typing import Annotated, Literal, Optional

from pydantic import AfterValidator, BaseModel, Field

from app.schemas.common import ORM, DirectoryItem, _strip
from app.schemas.resumes import SeekerBrief
from app.schemas.vacancies import EmployerBrief

Comment = Annotated[Optional[str], Field(max_length=5000), AfterValidator(_strip)]


class ResponseIn(BaseModel):
    vacancy_id: int
    resume_id: int
    cover_letter: Comment = None


class ResponseStatusIn(BaseModel):
    status: Literal["viewed", "invited", "rejected"]
    comment: Comment = None


class VacancyShort(ORM):
    id: int
    title: str
    status: str
    city: Optional[DirectoryItem]
    salary_min: Optional[float]
    salary_max: Optional[float]
    currency: Optional[str]
    employer: EmployerBrief


class ResumeShort(ORM):
    id: int
    desired_position: str
    desired_salary: Optional[float]
    currency: Optional[str]
    status: str
    city: Optional[DirectoryItem]
    job_seeker: SeekerBrief


class ResponseOut(ORM):
    id: int
    status: str
    cover_letter: Optional[str]
    employer_comment: Optional[str]
    created_at: datetime
    updated_at: datetime
    vacancy: VacancyShort
    resume: ResumeShort
    can_withdraw: bool = False


class Page(BaseModel):
    items: list
    total: int
    page: int
    pages: int
