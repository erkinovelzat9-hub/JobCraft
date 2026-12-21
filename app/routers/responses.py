from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.enums import ResponseStatus, ResumeStatus, VacancyStatus
from app.models import Resume, Response, User, Vacancy
from app.schemas.responses import ResponseIn, ResponseOut, ResponseStatusIn
from app.security import require_employer, require_job_seeker
from app.services import notifications
from app.services.common import get_or_404

router = APIRouter(prefix="/api", tags=["Отклики"])

# Отклик можно отозвать, пока работодатель не принял решение
WITHDRAWABLE = {ResponseStatus.SENT, ResponseStatus.VIEWED}


def to_out(response: Response) -> ResponseOut:
    out = ResponseOut.model_validate(response)
    out.can_withdraw = response.status in WITHDRAWABLE
    return out


# ------------------------------ Соискатель -------------------------------- #
@router.post("/responses", response_model=ResponseOut, status_code=201, summary="Откликнуться на вакансию")
def create_response(
    data: ResponseIn,
    background: BackgroundTasks,
    user: User = Depends(require_job_seeker),
    db: Session = Depends(get_db),
):
    vacancy = get_or_404(db, Vacancy, data.vacancy_id, "Вакансия не найдена")
    if vacancy.status != VacancyStatus.PUBLISHED or vacancy.employer.user.is_blocked:
        raise HTTPException(status.HTTP_409_CONFLICT, "Откликнуться можно только на опубликованную вакансию")
    resume = get_or_404(db, Resume, data.resume_id, "Резюме не найдено")
    if resume.job_seeker_id != user.job_seeker.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Резюме не найдено")
    if resume.status not in (ResumeStatus.PUBLISHED, ResumeStatus.HIDDEN):
        raise HTTPException(status.HTTP_409_CONFLICT, "Для отклика нужно резюме, прошедшее модерацию")

    existing = db.scalars(
        select(Response).join(Resume).where(
            Response.vacancy_id == vacancy.id, Resume.job_seeker_id == user.job_seeker.id
        )
    ).all()
    if any(r.status != ResponseStatus.WITHDRAWN for r in existing):
        raise HTTPException(status.HTTP_409_CONFLICT, "Вы уже откликнулись на эту вакансию")

    response = next((r for r in existing if r.resume_id == resume.id), None)
    if response:  # повторный отклик тем же резюме после отзыва
        response.status = ResponseStatus.SENT
        response.cover_letter = data.cover_letter
        response.employer_comment = None
    else:
        response = Response(vacancy=vacancy, resume=resume, cover_letter=data.cover_letter, status=ResponseStatus.SENT)
        db.add(response)
    db.commit()
    db.refresh(response)
    background.add_task(notifications.new_response, response.id)
    return to_out(response)


@router.get("/my/responses", response_model=list[ResponseOut], summary="Мои отклики и их статусы")
def my_responses(user: User = Depends(require_job_seeker), db: Session = Depends(get_db)):
    responses = db.scalars(
        select(Response).join(Resume).where(Resume.job_seeker_id == user.job_seeker.id)
        .order_by(Response.updated_at.desc())
    ).all()
    return [to_out(r) for r in responses]


@router.post("/my/responses/{response_id}/withdraw", response_model=ResponseOut, summary="Отозвать отклик")
def withdraw_response(response_id: int, user: User = Depends(require_job_seeker), db: Session = Depends(get_db)):
    response = get_or_404(db, Response, response_id, "Отклик не найден")
    if response.resume.job_seeker_id != user.job_seeker.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Отклик не найден")
    if response.status not in WITHDRAWABLE:
        raise HTTPException(status.HTTP_409_CONFLICT, "Отклик уже рассмотрен работодателем, отозвать его нельзя")
    response.status = ResponseStatus.WITHDRAWN
    db.commit()
    db.refresh(response)
    return to_out(response)


# ------------------------------ Работодатель ------------------------------ #
def own_response(db: Session, response_id: int, user: User) -> Response:
    response = get_or_404(db, Response, response_id, "Отклик не найден")
    if response.vacancy.employer_id != user.employer.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Отклик не найден")
    return response


@router.get("/employer/responses", response_model=list[ResponseOut], summary="Отклики на мои вакансии")
def employer_responses(
    vacancy_id: Optional[int] = None,
    status_filter: Optional[ResponseStatus] = Query(None, alias="status"),
    user: User = Depends(require_employer),
    db: Session = Depends(get_db),
):
    stmt = select(Response).join(Vacancy).where(Vacancy.employer_id == user.employer.id)
    if vacancy_id:
        stmt = stmt.where(Response.vacancy_id == vacancy_id)
    if status_filter:
        stmt = stmt.where(Response.status == status_filter)
    else:
        # Отозванные отклики по умолчанию не показываем
        stmt = stmt.where(Response.status != ResponseStatus.WITHDRAWN)
    return [to_out(r) for r in db.scalars(stmt.order_by(Response.created_at.desc())).all()]


@router.post("/employer/responses/{response_id}/status", response_model=ResponseOut, summary="Изменить статус отклика")
def set_response_status(
    response_id: int,
    data: ResponseStatusIn,
    background: BackgroundTasks,
    user: User = Depends(require_employer),
    db: Session = Depends(get_db),
):
    response = own_response(db, response_id, user)
    if response.status == ResponseStatus.WITHDRAWN:
        raise HTTPException(status.HTTP_409_CONFLICT, "Кандидат отозвал отклик")
    if data.status == ResponseStatus.VIEWED and response.status != ResponseStatus.SENT:
        raise HTTPException(status.HTTP_409_CONFLICT, "Отклик уже просмотрен")
    changed = response.status != data.status
    response.status = data.status
    if data.comment is not None:
        response.employer_comment = data.comment
    db.commit()
    db.refresh(response)
    if changed:
        background.add_task(notifications.response_status_changed, response.id)
    return to_out(response)
