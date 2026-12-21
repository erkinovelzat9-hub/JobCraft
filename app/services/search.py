"""Построение запросов поиска и фильтрации вакансий и резюме."""
import math
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Literal, Optional

from fastapi import Query
from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.orm import Session

from app.enums import Currency, EmploymentType, Experience, ResumeStatus, Schedule, VacancyStatus
from app.models import Employer, JobSeeker, Resume, Skill, User, Vacancy

Sort = Literal["date", "salary_desc", "salary_asc"]


@dataclass
class SearchParams:
    q: Optional[str] = None
    city_id: Optional[int] = None
    industry_id: Optional[int] = None
    salary_from: Optional[Decimal] = None
    salary_to: Optional[Decimal] = None
    currency: Optional[str] = None
    schedule: list[str] = field(default_factory=list)
    employment_type: list[str] = field(default_factory=list)
    experience: list[str] = field(default_factory=list)
    skills: list[str] = field(default_factory=list)
    sort: str = "date"
    page: int = 1
    per_page: int = 20


def search_params(
    q: Optional[str] = Query(None, max_length=200, description="Ключевые слова"),
    city_id: Optional[int] = Query(None, description="Город"),
    industry_id: Optional[int] = Query(None, description="Отрасль"),
    salary_from: Optional[Decimal] = Query(None, ge=0, le=10**10, description="Зарплата от"),
    salary_to: Optional[Decimal] = Query(None, ge=0, le=10**10, description="Зарплата до"),
    currency: Optional[Currency] = Query(None),
    schedule: list[Schedule] = Query([], description="График (можно несколько)"),
    employment_type: list[EmploymentType] = Query([], description="Тип занятости (можно несколько)"),
    experience: list[Experience] = Query([], description="Опыт (можно несколько)"),
    skills: list[str] = Query([], max_length=20, description="Ключевые навыки (все должны совпасть)"),
    sort: Sort = Query("date", description="date — по дате публикации, salary_desc / salary_asc — по зарплате"),
    page: int = Query(1, ge=1, le=10000),
    per_page: int = Query(20, ge=1, le=100),
) -> SearchParams:
    return SearchParams(
        q=q.strip() if q and q.strip() else None, city_id=city_id, industry_id=industry_id,
        salary_from=salary_from, salary_to=salary_to, currency=currency,
        schedule=list(schedule), employment_type=list(employment_type), experience=list(experience),
        skills=[s for s in skills if s.strip()][:20], sort=sort, page=page, per_page=per_page,
    )


def _skills_filter(skill_rel, names: list[str]):
    """Объект содержит все перечисленные навыки (без учёта регистра)."""
    conds = []
    for name in names:
        name = name.strip().lower()
        if name:
            conds.append(skill_rel.any(func.lower(Skill.name) == name))
    return and_(*conds) if conds else None


def vacancy_query(p: SearchParams) -> Select:
    stmt = (
        select(Vacancy)
        .join(Employer, Employer.id == Vacancy.employer_id)
        .join(User, User.id == Employer.user_id)
        .where(Vacancy.status == VacancyStatus.PUBLISHED, User.is_blocked.is_(False))
    )
    if p.q:
        stmt = stmt.where(or_(
            Vacancy.title.icontains(p.q, autoescape=True), Vacancy.description.icontains(p.q, autoescape=True), Employer.company_name.icontains(p.q, autoescape=True),
            Vacancy.skills.any(Skill.name.icontains(p.q, autoescape=True)),
        ))
    if p.city_id:
        stmt = stmt.where(Vacancy.city_id == p.city_id)
    if p.industry_id:
        stmt = stmt.where(or_(Vacancy.industry_id == p.industry_id,
                              and_(Vacancy.industry_id.is_(None), Employer.industry_id == p.industry_id)))
    if p.currency:
        stmt = stmt.where(Vacancy.currency == p.currency)
    if p.salary_from is not None:
        # Вакансия может платить не меньше salary_from
        stmt = stmt.where(func.coalesce(Vacancy.salary_max, Vacancy.salary_min) >= p.salary_from)
    if p.salary_to is not None:
        stmt = stmt.where(func.coalesce(Vacancy.salary_min, Vacancy.salary_max) <= p.salary_to)
    if p.schedule:
        stmt = stmt.where(Vacancy.schedule.in_(p.schedule))
    if p.employment_type:
        stmt = stmt.where(Vacancy.employment_type.in_(p.employment_type))
    if p.experience:
        stmt = stmt.where(Vacancy.required_experience.in_(p.experience))
    skills = _skills_filter(Vacancy.skills, p.skills)
    if skills is not None:
        stmt = stmt.where(skills)

    salary = func.coalesce(Vacancy.salary_max, Vacancy.salary_min)
    if p.sort == "salary_desc":
        stmt = stmt.order_by(salary.desc().nulls_last(), Vacancy.published_at.desc())
    elif p.sort == "salary_asc":
        stmt = stmt.order_by(func.coalesce(Vacancy.salary_min, Vacancy.salary_max).asc().nulls_last(), Vacancy.published_at.desc())
    else:
        stmt = stmt.order_by(Vacancy.published_at.desc(), Vacancy.id.desc())
    return stmt


def resume_query(p: SearchParams) -> Select:
    stmt = (
        select(Resume)
        .join(JobSeeker, JobSeeker.id == Resume.job_seeker_id)
        .join(User, User.id == JobSeeker.user_id)
        .where(Resume.status == ResumeStatus.PUBLISHED, User.is_blocked.is_(False))
    )
    if p.q:
        stmt = stmt.where(or_(
            Resume.desired_position.icontains(p.q, autoescape=True), Resume.about.icontains(p.q, autoescape=True),
            Resume.skills.any(Skill.name.icontains(p.q, autoescape=True)),
        ))
    if p.city_id:
        stmt = stmt.where(Resume.city_id == p.city_id)
    if p.industry_id:
        stmt = stmt.where(Resume.industry_id == p.industry_id)
    if p.currency:
        stmt = stmt.where(Resume.currency == p.currency)
    if p.salary_from is not None:
        stmt = stmt.where(Resume.desired_salary >= p.salary_from)
    if p.salary_to is not None:
        stmt = stmt.where(Resume.desired_salary <= p.salary_to)
    if p.schedule:
        stmt = stmt.where(Resume.schedule.in_(p.schedule))
    if p.employment_type:
        stmt = stmt.where(Resume.employment_type.in_(p.employment_type))
    if p.experience:
        stmt = stmt.where(Resume.experience_level.in_(p.experience))
    skills = _skills_filter(Resume.skills, p.skills)
    if skills is not None:
        stmt = stmt.where(skills)

    if p.sort == "salary_desc":
        stmt = stmt.order_by(Resume.desired_salary.desc().nulls_last(), Resume.published_at.desc())
    elif p.sort == "salary_asc":
        stmt = stmt.order_by(Resume.desired_salary.asc().nulls_last(), Resume.published_at.desc())
    else:
        stmt = stmt.order_by(Resume.published_at.desc(), Resume.id.desc())
    return stmt


def paginate(db: Session, stmt: Select, page: int, per_page: int) -> tuple[list, int, int]:
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    items = db.scalars(stmt.offset((page - 1) * per_page).limit(per_page)).unique().all()
    return list(items), total, max(1, math.ceil(total / per_page))
