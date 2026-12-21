"""Правила доступа к резюме, вакансиям и контактам кандидатов."""
from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.enums import ContactsVisibility, ResponseStatus, ResumeStatus, Role, VacancyStatus
from app.models import Resume, Response, User, Vacancy


def employer_has_response(db: Session, employer_id: int, *, resume_id: int | None = None, job_seeker_id: int | None = None) -> bool:
    """Есть ли действующий (не отозванный) отклик на вакансию работодателя от этого резюме / соискателя."""
    stmt = (
        select(Response.id)
        .join(Vacancy, Vacancy.id == Response.vacancy_id)
        .join(Resume, Resume.id == Response.resume_id)
        .where(Vacancy.employer_id == employer_id, Response.status != ResponseStatus.WITHDRAWN)
    )
    if resume_id is not None:
        stmt = stmt.where(Response.resume_id == resume_id)
    if job_seeker_id is not None:
        stmt = stmt.where(Resume.job_seeker_id == job_seeker_id)
    return db.scalar(select(exists(stmt))) or False


def can_view_resume(db: Session, resume: Resume, user: User | None) -> bool:
    if user is None:
        return False
    if user.role == Role.ADMIN:
        return True
    if user.role == Role.JOB_SEEKER:
        return user.job_seeker is not None and resume.job_seeker_id == user.job_seeker.id
    if user.role == Role.EMPLOYER:
        if resume.job_seeker.user.is_blocked:
            return False
        if resume.status == ResumeStatus.PUBLISHED:
            return True
        return employer_has_response(db, user.employer.id, resume_id=resume.id)
    return False


def resume_contacts(db: Session, resume: Resume, user: User) -> tuple[dict | None, str | None]:
    """Вернуть (контакты, причина_скрытия) с учётом настроек видимости соискателя."""
    seeker = resume.job_seeker
    contacts = {
        "email": seeker.contact_email or seeker.user.email,
        "phone": seeker.contact_phone or seeker.user.phone,
    }
    if user.role == Role.ADMIN or (user.role == Role.JOB_SEEKER and seeker.user_id == user.id):
        return contacts, None
    if user.role != Role.EMPLOYER:
        return None, "Контакты доступны только работодателям"
    visibility = seeker.contacts_visibility
    if visibility == ContactsVisibility.ALL_EMPLOYERS:
        return contacts, None
    if visibility == ContactsVisibility.ON_RESPONSE:
        if employer_has_response(db, user.employer.id, job_seeker_id=seeker.id):
            return contacts, None
        return None, "Кандидат открывает контакты только работодателям, на чьи вакансии он откликнулся"
    return None, "Кандидат скрыл свои контакты"


def can_view_vacancy(db: Session, vacancy: Vacancy, user: User | None) -> bool:
    if vacancy.status == VacancyStatus.PUBLISHED and not vacancy.employer.user.is_blocked:
        return True
    if user is None:
        return False
    if user.role == Role.ADMIN:
        return True
    if user.role == Role.EMPLOYER:
        return vacancy.employer_id == user.employer.id
    if user.role == Role.JOB_SEEKER:
        stmt = select(Response.id).join(Resume).where(
            Response.vacancy_id == vacancy.id, Resume.job_seeker_id == user.job_seeker.id
        )
        return db.scalar(select(exists(stmt))) or False
    return False
