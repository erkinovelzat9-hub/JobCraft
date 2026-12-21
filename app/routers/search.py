from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.enums import Role
from app.models import FavoriteResume, FavoriteVacancy, User
from app.schemas.resumes import ResumeListItem
from app.schemas.vacancies import VacancyListItem
from app.security import get_optional_user, require_roles
from app.services.search import SearchParams, paginate, resume_query, search_params, vacancy_query

router = APIRouter(prefix="/api", tags=["Поиск"])


@router.get("/vacancies", summary="Поиск опубликованных вакансий с фильтрами и сортировкой")
def search_vacancies(
    p: SearchParams = Depends(search_params),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    items, total, pages = paginate(db, vacancy_query(p), p.page, p.per_page)
    favorites: set[int] = set()
    if user and user.role == Role.JOB_SEEKER and items:
        favorites = set(db.scalars(select(FavoriteVacancy.vacancy_id).where(
            FavoriteVacancy.job_seeker_id == user.job_seeker.id,
            FavoriteVacancy.vacancy_id.in_([v.id for v in items]),
        )))
    out = []
    for v in items:
        item = VacancyListItem.model_validate(v)
        item.is_favorite = v.id in favorites
        out.append(item)
    return {"items": out, "total": total, "page": p.page, "pages": pages}


@router.get("/resumes", summary="Поиск опубликованных резюме (для работодателей)")
def search_resumes(
    p: SearchParams = Depends(search_params),
    user: User = Depends(require_roles(Role.EMPLOYER, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    items, total, pages = paginate(db, resume_query(p), p.page, p.per_page)
    favorites: set[int] = set()
    if user.role == Role.EMPLOYER and items:
        favorites = set(db.scalars(select(FavoriteResume.resume_id).where(
            FavoriteResume.employer_id == user.employer.id,
            FavoriteResume.resume_id.in_([r.id for r in items]),
        )))
    out = []
    for r in items:
        item = ResumeListItem.model_validate(r)
        item.is_favorite = r.id in favorites
        out.append(item)
    return {"items": out, "total": total, "page": p.page, "pages": pages}
