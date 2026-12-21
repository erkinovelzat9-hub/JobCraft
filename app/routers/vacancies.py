from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.enums import Role, VacancyStatus
from app.models import FavoriteVacancy, Resume, Response, User, Vacancy
from app.schemas.vacancies import VacancyIn, VacancyListItem, VacancyOut
from app.security import get_optional_user, require_employer
from app.services.access import can_view_vacancy
from app.services.common import check_refs, get_or_404, resolve_skills

router = APIRouter(prefix="/api", tags=["Вакансии"])


def responses_count(db: Session, vacancy_id: int) -> int:
    return db.scalar(select(func.count()).select_from(Response).where(Response.vacancy_id == vacancy_id)) or 0


def serialize_vacancy(db: Session, vacancy: Vacancy, user: User | None) -> VacancyOut:
    out = VacancyOut.model_validate(vacancy)
    if user is None:
        return out
    if user.role == Role.EMPLOYER and vacancy.employer_id == user.employer.id:
        out.is_owner = True
        out.responses_count = responses_count(db, vacancy.id)
    elif user.role == Role.JOB_SEEKER:
        seeker_id = user.job_seeker.id
        out.is_favorite = db.get(FavoriteVacancy, (seeker_id, vacancy.id)) is not None
        out.my_response_status = db.scalar(
            select(Response.status)
            .join(Resume)
            .where(Response.vacancy_id == vacancy.id, Resume.job_seeker_id == seeker_id)
            .order_by(Response.created_at.desc())
            .limit(1)
        )
    return out


def own_vacancy(db: Session, vacancy_id: int, user: User) -> Vacancy:
    vacancy = get_or_404(db, Vacancy, vacancy_id, "Вакансия не найдена")
    if vacancy.employer_id != user.employer.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Вакансия не найдена")
    return vacancy


def apply_vacancy_data(db: Session, vacancy: Vacancy, data: VacancyIn) -> None:
    check_refs(db, city_id=data.city_id, industry_id=data.industry_id)
    for field, value in data.model_dump(exclude={"skills"}).items():
        setattr(vacancy, field, value)
    vacancy.skills = resolve_skills(db, data.skills)


def require_company_profile(user: User) -> None:
    if not user.employer.company_name:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Сначала заполните профиль компании")


@router.get("/my/vacancies", response_model=list[VacancyListItem], summary="Мои вакансии")
def my_vacancies(user: User = Depends(require_employer), db: Session = Depends(get_db)):
    vacancies = db.scalars(
        select(Vacancy).where(Vacancy.employer_id == user.employer.id).order_by(Vacancy.updated_at.desc())
    ).all()
    result = []
    for v in vacancies:
        item = VacancyListItem.model_validate(v)
        item.responses_count = responses_count(db, v.id)
        result.append(item)
    return result


@router.post("/my/vacancies", response_model=VacancyOut, status_code=201, summary="Создать вакансию (уходит на модерацию)")
def create_vacancy(data: VacancyIn, user: User = Depends(require_employer), db: Session = Depends(get_db)):
    require_company_profile(user)
    vacancy = Vacancy(employer=user.employer, status=VacancyStatus.MODERATION)
    db.add(vacancy)
    apply_vacancy_data(db, vacancy, data)
    db.commit()
    db.refresh(vacancy)
    return serialize_vacancy(db, vacancy, user)


@router.put("/my/vacancies/{vacancy_id}", response_model=VacancyOut, summary="Изменить вакансию")
def update_vacancy(vacancy_id: int, data: VacancyIn, user: User = Depends(require_employer), db: Session = Depends(get_db)):
    vacancy = own_vacancy(db, vacancy_id, user)
    if vacancy.status == VacancyStatus.ARCHIVED:
        raise HTTPException(status.HTTP_409_CONFLICT, "Вакансия в архиве. Восстановите её, чтобы редактировать")
    apply_vacancy_data(db, vacancy, data)
    # Любое изменение вакансии проходит повторную модерацию
    vacancy.status = VacancyStatus.MODERATION
    vacancy.rejection_reason = None
    db.commit()
    db.refresh(vacancy)
    return serialize_vacancy(db, vacancy, user)


@router.post("/my/vacancies/{vacancy_id}/archive", response_model=VacancyOut, summary="Перенести вакансию в архив")
def archive_vacancy(vacancy_id: int, user: User = Depends(require_employer), db: Session = Depends(get_db)):
    vacancy = own_vacancy(db, vacancy_id, user)
    if vacancy.status == VacancyStatus.ARCHIVED:
        raise HTTPException(status.HTTP_409_CONFLICT, "Вакансия уже в архиве")
    vacancy.status = VacancyStatus.ARCHIVED
    db.commit()
    db.refresh(vacancy)
    return serialize_vacancy(db, vacancy, user)


@router.post("/my/vacancies/{vacancy_id}/restore", response_model=VacancyOut, summary="Вернуть вакансию из архива на модерацию")
def restore_vacancy(vacancy_id: int, user: User = Depends(require_employer), db: Session = Depends(get_db)):
    vacancy = own_vacancy(db, vacancy_id, user)
    if vacancy.status != VacancyStatus.ARCHIVED:
        raise HTTPException(status.HTTP_409_CONFLICT, "Вакансия не в архиве")
    vacancy.status = VacancyStatus.MODERATION
    vacancy.rejection_reason = None
    db.commit()
    db.refresh(vacancy)
    return serialize_vacancy(db, vacancy, user)


@router.delete("/my/vacancies/{vacancy_id}", status_code=204, summary="Удалить вакансию")
def delete_vacancy(vacancy_id: int, user: User = Depends(require_employer), db: Session = Depends(get_db)):
    db.delete(own_vacancy(db, vacancy_id, user))
    db.commit()


@router.get("/vacancies/{vacancy_id}", response_model=VacancyOut, summary="Просмотр вакансии")
def get_vacancy(vacancy_id: int, user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    vacancy = get_or_404(db, Vacancy, vacancy_id, "Вакансия не найдена")
    if not can_view_vacancy(db, vacancy, user):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Вакансия не найдена")
    return serialize_vacancy(db, vacancy, user)
