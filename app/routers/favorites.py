from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import FavoriteResume, FavoriteVacancy, Resume, User, Vacancy
from app.schemas.resumes import ResumeListItem
from app.schemas.vacancies import VacancyListItem
from app.security import require_employer, require_job_seeker
from app.services.access import can_view_resume, can_view_vacancy
from app.services.common import get_or_404

router = APIRouter(prefix="/api/favorites", tags=["Избранное"])


# ------------------------- Соискатель: вакансии ---------------------------- #
@router.get("/vacancies", summary="Избранные вакансии соискателя")
def favorite_vacancies(user: User = Depends(require_job_seeker), db: Session = Depends(get_db)):
    favs = db.scalars(
        select(FavoriteVacancy).where(FavoriteVacancy.job_seeker_id == user.job_seeker.id)
        .order_by(FavoriteVacancy.created_at.desc())
    ).all()
    result = []
    for f in favs:
        item = VacancyListItem.model_validate(f.vacancy)
        item.is_favorite = True
        result.append(item)
    return result


@router.post("/vacancies/{vacancy_id}", status_code=201, summary="Добавить вакансию в избранное")
def add_favorite_vacancy(vacancy_id: int, user: User = Depends(require_job_seeker), db: Session = Depends(get_db)):
    vacancy = get_or_404(db, Vacancy, vacancy_id, "Вакансия не найдена")
    if not can_view_vacancy(db, vacancy, user):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Вакансия не найдена")
    if db.get(FavoriteVacancy, (user.job_seeker.id, vacancy_id)) is None:
        db.add(FavoriteVacancy(job_seeker_id=user.job_seeker.id, vacancy_id=vacancy_id))
        db.commit()
    return {"is_favorite": True}


@router.delete("/vacancies/{vacancy_id}", summary="Убрать вакансию из избранного")
def remove_favorite_vacancy(vacancy_id: int, user: User = Depends(require_job_seeker), db: Session = Depends(get_db)):
    fav = db.get(FavoriteVacancy, (user.job_seeker.id, vacancy_id))
    if fav:
        db.delete(fav)
        db.commit()
    return {"is_favorite": False}


# ------------------------- Работодатель: резюме ---------------------------- #
@router.get("/resumes", summary="Избранные резюме работодателя")
def favorite_resumes(user: User = Depends(require_employer), db: Session = Depends(get_db)):
    favs = db.scalars(
        select(FavoriteResume).where(FavoriteResume.employer_id == user.employer.id)
        .order_by(FavoriteResume.created_at.desc())
    ).all()
    result = []
    for f in favs:
        item = ResumeListItem.model_validate(f.resume)
        item.is_favorite = True
        result.append(item)
    return result


@router.post("/resumes/{resume_id}", status_code=201, summary="Добавить резюме в избранное")
def add_favorite_resume(resume_id: int, user: User = Depends(require_employer), db: Session = Depends(get_db)):
    resume = get_or_404(db, Resume, resume_id, "Резюме не найдено")
    if not can_view_resume(db, resume, user):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Резюме не найдено")
    if db.get(FavoriteResume, (user.employer.id, resume_id)) is None:
        db.add(FavoriteResume(employer_id=user.employer.id, resume_id=resume_id))
        db.commit()
    return {"is_favorite": True}


@router.delete("/resumes/{resume_id}", summary="Убрать резюме из избранного")
def remove_favorite_resume(resume_id: int, user: User = Depends(require_employer), db: Session = Depends(get_db)):
    fav = db.get(FavoriteResume, (user.employer.id, resume_id))
    if fav:
        db.delete(fav)
        db.commit()
    return {"is_favorite": False}
