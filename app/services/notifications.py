"""Уведомления пользователей о событиях платформы (ТЗ 4.1.5).

- новый отклик — работодателю;
- смена статуса отклика — соискателю;
- результат модерации — владельцу резюме или вакансии.

Функции вызываются в фоне (BackgroundTasks) и сами открывают сессию БД.
Уведомление уходит на e-mail; если у пользователя нет e-mail — коротким SMS.
"""
import logging

from app import config
from app.database import SessionLocal
from app.enums import LABELS
from app.models import Resume, Response, User, Vacancy
from app.services.messaging import send_email, send_sms

log = logging.getLogger("jobcraft.notifications")

# Тесты подменяют фабрику сессий на тестовую БД
session_factory = SessionLocal


def _notify(user: User, subject: str, body: str, email: str | None = None) -> None:
    if user.is_blocked:
        return
    address = email or user.email
    if address:
        send_email(address, f"JobCraft: {subject}", body + f"\n\n—\nJobCraft, {config.APP_BASE_URL}")
    elif user.phone:
        send_sms(user.phone, f"JobCraft: {subject}")


def new_response(response_id: int) -> None:
    with session_factory() as db:
        r = db.get(Response, response_id)
        if r is None:
            return
        seeker = r.resume.job_seeker
        name = " ".join(filter(None, [seeker.first_name, seeker.last_name])) or "Кандидат"
        body = (
            f"На вакансию «{r.vacancy.title}» откликнулся {name} "
            f"(резюме «{r.resume.desired_position}»).\n\n"
            f"Посмотреть отклик: {config.APP_BASE_URL}/employer/responses?vacancy_id={r.vacancy_id}"
        )
        _notify(r.vacancy.employer.user, f"новый отклик на вакансию «{r.vacancy.title}»", body)


def response_status_changed(response_id: int) -> None:
    with session_factory() as db:
        r = db.get(Response, response_id)
        if r is None:
            return
        status = LABELS["response_status"].get(r.status, r.status)
        company = r.vacancy.employer.company_name
        body = f"Статус вашего отклика на вакансию «{r.vacancy.title}» ({company}): {status}."
        if r.employer_comment:
            body += f"\n\nСообщение работодателя:\n{r.employer_comment}"
        body += f"\n\nВсе отклики: {config.APP_BASE_URL}/my/responses"
        seeker = r.resume.job_seeker
        _notify(seeker.user, f"отклик на «{r.vacancy.title}»: {status.lower()}", body, seeker.contact_email)


def moderation_result(kind: str, obj_id: int) -> None:
    with session_factory() as db:
        if kind == "resumes":
            obj = db.get(Resume, obj_id)
            if obj is None:
                return
            owner, title, what = obj.job_seeker.user, obj.desired_position, "Ваше резюме"
            link = f"{config.APP_BASE_URL}/my/resumes"
        else:
            obj = db.get(Vacancy, obj_id)
            if obj is None:
                return
            owner, title, what = obj.employer.user, obj.title, "Ваша вакансия"
            link = f"{config.APP_BASE_URL}/my/vacancies"
        if obj.status == "published":
            subject = f"«{title}» опубликовано" if kind == "resumes" else f"вакансия «{title}» опубликована"
            body = f"{what} «{title}» прошло модерацию и опубликовано." if kind == "resumes" \
                else f"{what} «{title}» прошла модерацию и опубликована."
        else:
            subject = f"«{title}» отклонено модератором" if kind == "resumes" else f"вакансия «{title}» отклонена"
            body = f"{what} «{title}» не прошло модерацию." if kind == "resumes" \
                else f"{what} «{title}» не прошла модерацию."
            body += f"\n\nПричина: {obj.rejection_reason}\n\nИсправьте замечания и отправьте снова."
        _notify(owner, subject, body + f"\n\n{link}")
