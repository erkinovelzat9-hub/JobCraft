"""ORM-модели JobCraft (SQLAlchemy 2).

Перечислимые поля хранятся строками и ограничены CHECK-ограничениями,
чтобы в БД нельзя было записать недопустимую роль или статус.
"""
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.enums import (
    CodePurpose,
    ContactsVisibility,
    Currency,
    EmploymentType,
    Experience,
    ResponseStatus,
    ResumeStatus,
    Role,
    Schedule,
    VacancyStatus,
    values,
)


def _in(column: str, enum_cls, name: str, nullable: bool = False) -> CheckConstraint:
    allowed = ", ".join(f"'{v}'" for v in values(enum_cls))
    expr = f"{column} IN ({allowed})"
    if nullable:
        expr = f"{column} IS NULL OR {expr}"
    return CheckConstraint(expr, name=name)


def _now() -> Mapped[datetime]:
    return mapped_column(DateTime, server_default=func.now(), nullable=False)


# --------------------------------------------------------------------------- #
# Справочники
# --------------------------------------------------------------------------- #
class City(Base):
    __tablename__ = "cities"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)


class Industry(Base):
    __tablename__ = "industries"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150), unique=True)


class Skill(Base):
    __tablename__ = "skills"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)


resume_skills = Table(
    "resume_skills",
    Base.metadata,
    Column("resume_id", ForeignKey("resumes.id", ondelete="CASCADE"), primary_key=True),
    Column("skill_id", ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True),
)

vacancy_skills = Table(
    "vacancy_skills",
    Base.metadata,
    Column("vacancy_id", ForeignKey("vacancies.id", ondelete="CASCADE"), primary_key=True),
    Column("skill_id", ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True),
)


# --------------------------------------------------------------------------- #
# Пользователи и профили
# --------------------------------------------------------------------------- #
class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        _in("role", Role, "ck_users_role"),
        CheckConstraint("email IS NOT NULL OR phone IS NOT NULL", name="ck_users_login"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), unique=True)
    phone: Mapped[Optional[str]] = mapped_column(String(20), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20))
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    is_blocked: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    blocked_reason: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = _now()

    job_seeker: Mapped[Optional["JobSeeker"]] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    employer: Mapped[Optional["Employer"]] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )


class JobSeeker(Base):
    __tablename__ = "job_seekers"
    __table_args__ = (_in("contacts_visibility", ContactsVisibility, "ck_job_seekers_visibility"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    last_name: Mapped[str] = mapped_column(String(100), default="", server_default="")
    first_name: Mapped[str] = mapped_column(String(100), default="", server_default="")
    middle_name: Mapped[Optional[str]] = mapped_column(String(100))
    birth_date: Mapped[Optional[date]] = mapped_column(Date)
    city_id: Mapped[Optional[int]] = mapped_column(ForeignKey("cities.id", ondelete="SET NULL"))
    photo_url: Mapped[Optional[str]] = mapped_column(String(255))
    contact_email: Mapped[Optional[str]] = mapped_column(String(255))
    contact_phone: Mapped[Optional[str]] = mapped_column(String(20))
    contacts_visibility: Mapped[str] = mapped_column(
        String(20), default=ContactsVisibility.ON_RESPONSE.value,
        server_default=ContactsVisibility.ON_RESPONSE.value,
    )

    user: Mapped["User"] = relationship(back_populates="job_seeker")
    city: Mapped[Optional["City"]] = relationship()
    resumes: Mapped[list["Resume"]] = relationship(
        back_populates="job_seeker", cascade="all, delete-orphan"
    )


class Employer(Base):
    __tablename__ = "employers"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    company_name: Mapped[str] = mapped_column(String(150), default="", server_default="")
    description: Mapped[Optional[str]] = mapped_column(Text)
    logo_url: Mapped[Optional[str]] = mapped_column(String(255))
    website: Mapped[Optional[str]] = mapped_column(String(255))
    city_id: Mapped[Optional[int]] = mapped_column(ForeignKey("cities.id", ondelete="SET NULL"))
    industry_id: Mapped[Optional[int]] = mapped_column(ForeignKey("industries.id", ondelete="SET NULL"))

    user: Mapped["User"] = relationship(back_populates="employer")
    city: Mapped[Optional["City"]] = relationship()
    industry: Mapped[Optional["Industry"]] = relationship()
    vacancies: Mapped[list["Vacancy"]] = relationship(
        back_populates="employer", cascade="all, delete-orphan"
    )


# --------------------------------------------------------------------------- #
# Резюме
# --------------------------------------------------------------------------- #
class Resume(Base):
    __tablename__ = "resumes"
    __table_args__ = (
        _in("status", ResumeStatus, "ck_resumes_status"),
        _in("currency", Currency, "ck_resumes_currency", nullable=True),
        _in("schedule", Schedule, "ck_resumes_schedule", nullable=True),
        _in("employment_type", EmploymentType, "ck_resumes_employment_type", nullable=True),
        _in("experience_level", Experience, "ck_resumes_experience", nullable=True),
        CheckConstraint("desired_salary IS NULL OR desired_salary >= 0", name="ck_resumes_salary"),
        Index("ix_resumes_status_published", "status", "published_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    job_seeker_id: Mapped[int] = mapped_column(ForeignKey("job_seekers.id", ondelete="CASCADE"), index=True)
    desired_position: Mapped[str] = mapped_column(String(150))
    desired_salary: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2))
    currency: Mapped[Optional[str]] = mapped_column(String(3))
    city_id: Mapped[Optional[int]] = mapped_column(ForeignKey("cities.id", ondelete="SET NULL"))
    industry_id: Mapped[Optional[int]] = mapped_column(ForeignKey("industries.id", ondelete="SET NULL"))
    schedule: Mapped[Optional[str]] = mapped_column(String(20))
    employment_type: Mapped[Optional[str]] = mapped_column(String(20))
    experience_level: Mapped[Optional[str]] = mapped_column(String(10))
    about: Mapped[Optional[str]] = mapped_column(Text)
    status: Mapped[str] = mapped_column(
        String(20), default=ResumeStatus.DRAFT.value, server_default=ResumeStatus.DRAFT.value
    )
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = _now()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime)

    job_seeker: Mapped["JobSeeker"] = relationship(back_populates="resumes")
    city: Mapped[Optional["City"]] = relationship()
    industry: Mapped[Optional["Industry"]] = relationship()
    skills: Mapped[list["Skill"]] = relationship(secondary=resume_skills, order_by="Skill.name")
    experiences: Mapped[list["ResumeExperience"]] = relationship(
        back_populates="resume", cascade="all, delete-orphan", order_by="ResumeExperience.start_date.desc()"
    )
    educations: Mapped[list["ResumeEducation"]] = relationship(
        back_populates="resume", cascade="all, delete-orphan", order_by="ResumeEducation.graduation_year.desc()"
    )
    responses: Mapped[list["Response"]] = relationship(back_populates="resume", cascade="all, delete-orphan")


class ResumeExperience(Base):
    __tablename__ = "resume_experiences"

    id: Mapped[int] = mapped_column(primary_key=True)
    resume_id: Mapped[int] = mapped_column(ForeignKey("resumes.id", ondelete="CASCADE"), index=True)
    company: Mapped[str] = mapped_column(String(150))
    position: Mapped[str] = mapped_column(String(150))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[Optional[date]] = mapped_column(Date)  # NULL — по настоящее время
    description: Mapped[Optional[str]] = mapped_column(Text)

    resume: Mapped["Resume"] = relationship(back_populates="experiences")


class ResumeEducation(Base):
    __tablename__ = "resume_educations"

    id: Mapped[int] = mapped_column(primary_key=True)
    resume_id: Mapped[int] = mapped_column(ForeignKey("resumes.id", ondelete="CASCADE"), index=True)
    institution: Mapped[str] = mapped_column(String(200))
    specialty: Mapped[Optional[str]] = mapped_column(String(200))
    degree: Mapped[Optional[str]] = mapped_column(String(100))
    graduation_year: Mapped[Optional[int]] = mapped_column()

    resume: Mapped["Resume"] = relationship(back_populates="educations")


# --------------------------------------------------------------------------- #
# Вакансии
# --------------------------------------------------------------------------- #
class Vacancy(Base):
    __tablename__ = "vacancies"
    __table_args__ = (
        _in("status", VacancyStatus, "ck_vacancies_status"),
        _in("currency", Currency, "ck_vacancies_currency", nullable=True),
        _in("schedule", Schedule, "ck_vacancies_schedule", nullable=True),
        _in("employment_type", EmploymentType, "ck_vacancies_employment_type", nullable=True),
        _in("required_experience", Experience, "ck_vacancies_experience", nullable=True),
        CheckConstraint(
            "salary_min IS NULL OR salary_max IS NULL OR salary_min <= salary_max",
            name="ck_vacancies_salary_range",
        ),
        Index("ix_vacancies_status_published", "status", "published_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    employer_id: Mapped[int] = mapped_column(ForeignKey("employers.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(150))
    city_id: Mapped[Optional[int]] = mapped_column(ForeignKey("cities.id", ondelete="SET NULL"))
    industry_id: Mapped[Optional[int]] = mapped_column(ForeignKey("industries.id", ondelete="SET NULL"))
    salary_min: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2))
    salary_max: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2))
    currency: Mapped[Optional[str]] = mapped_column(String(3))
    schedule: Mapped[Optional[str]] = mapped_column(String(20))
    employment_type: Mapped[Optional[str]] = mapped_column(String(20))
    required_experience: Mapped[Optional[str]] = mapped_column(String(10))
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    status: Mapped[str] = mapped_column(
        String(20), default=VacancyStatus.MODERATION.value, server_default=VacancyStatus.MODERATION.value
    )
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = _now()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime)

    employer: Mapped["Employer"] = relationship(back_populates="vacancies")
    city: Mapped[Optional["City"]] = relationship()
    industry: Mapped[Optional["Industry"]] = relationship()
    skills: Mapped[list["Skill"]] = relationship(secondary=vacancy_skills, order_by="Skill.name")
    responses: Mapped[list["Response"]] = relationship(back_populates="vacancy", cascade="all, delete-orphan")


# --------------------------------------------------------------------------- #
# Отклики и избранное
# --------------------------------------------------------------------------- #
class Response(Base):
    __tablename__ = "responses"
    __table_args__ = (
        _in("status", ResponseStatus, "ck_responses_status"),
        UniqueConstraint("vacancy_id", "resume_id", name="uq_responses_vacancy_resume"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    vacancy_id: Mapped[int] = mapped_column(ForeignKey("vacancies.id", ondelete="CASCADE"), index=True)
    resume_id: Mapped[int] = mapped_column(ForeignKey("resumes.id", ondelete="CASCADE"), index=True)
    cover_letter: Mapped[Optional[str]] = mapped_column(Text)
    status: Mapped[str] = mapped_column(
        String(20), default=ResponseStatus.SENT.value, server_default=ResponseStatus.SENT.value
    )
    employer_comment: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = _now()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )

    vacancy: Mapped["Vacancy"] = relationship(back_populates="responses")
    resume: Mapped["Resume"] = relationship(back_populates="responses")


class FavoriteResume(Base):
    """Резюме, добавленные работодателем в избранное."""

    __tablename__ = "favorite_resumes"

    employer_id: Mapped[int] = mapped_column(ForeignKey("employers.id", ondelete="CASCADE"), primary_key=True)
    resume_id: Mapped[int] = mapped_column(ForeignKey("resumes.id", ondelete="CASCADE"), primary_key=True)
    created_at: Mapped[datetime] = _now()

    resume: Mapped["Resume"] = relationship()


class FavoriteVacancy(Base):
    """Вакансии, добавленные соискателем в избранное."""

    __tablename__ = "favorite_vacancies"

    job_seeker_id: Mapped[int] = mapped_column(ForeignKey("job_seekers.id", ondelete="CASCADE"), primary_key=True)
    vacancy_id: Mapped[int] = mapped_column(ForeignKey("vacancies.id", ondelete="CASCADE"), primary_key=True)
    created_at: Mapped[datetime] = _now()

    vacancy: Mapped["Vacancy"] = relationship()


# --------------------------------------------------------------------------- #
# Одноразовые коды (подтверждение регистрации, сброс пароля, вход по коду)
# --------------------------------------------------------------------------- #
class OneTimeCode(Base):
    __tablename__ = "one_time_codes"
    __table_args__ = (
        _in("purpose", CodePurpose, "ck_one_time_codes_purpose"),
        Index("ix_one_time_codes_user_purpose", "user_id", "purpose"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    purpose: Mapped[str] = mapped_column(String(20))
    code_hash: Mapped[str] = mapped_column(String(64))
    attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    created_at: Mapped[datetime] = _now()
