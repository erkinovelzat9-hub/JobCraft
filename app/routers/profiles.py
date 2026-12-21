from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.enums import Role, VacancyStatus
from app.files import delete_media, save_image
from app.models import Employer, User, Vacancy
from app.schemas.profiles import EmployerIn, EmployerOut, JobSeekerIn, JobSeekerOut
from app.schemas.vacancies import VacancyListItem
from app.security import get_current_user, require_employer, require_job_seeker
from app.services.common import check_refs, get_or_404

router = APIRouter(prefix="/api", tags=["Профили"])


@router.get("/profile", summary="Профиль текущего пользователя")
def my_profile(user: User = Depends(get_current_user)):
    if user.role == Role.JOB_SEEKER:
        return {"role": user.role, "job_seeker": JobSeekerOut.model_validate(user.job_seeker)}
    if user.role == Role.EMPLOYER:
        return {"role": user.role, "employer": EmployerOut.model_validate(user.employer)}
    return {"role": user.role}


# ---------------------------- Соискатель ---------------------------------- #
@router.put("/profile/job-seeker", response_model=JobSeekerOut, summary="Изменить профиль соискателя")
def update_job_seeker(data: JobSeekerIn, user: User = Depends(require_job_seeker), db: Session = Depends(get_db)):
    check_refs(db, city_id=data.city_id)
    seeker = user.job_seeker
    for field, value in data.model_dump().items():
        setattr(seeker, field, value)
    db.commit()
    db.refresh(seeker)
    return seeker


@router.post("/profile/job-seeker/photo", response_model=JobSeekerOut, summary="Загрузить фото соискателя")
async def upload_photo(file: UploadFile = File(...), user: User = Depends(require_job_seeker), db: Session = Depends(get_db)):
    seeker = user.job_seeker
    url = await save_image(file, "photos")
    old, seeker.photo_url = seeker.photo_url, url
    db.commit()
    delete_media(old)
    db.refresh(seeker)
    return seeker


@router.delete("/profile/job-seeker/photo", response_model=JobSeekerOut, summary="Удалить фото")
def delete_photo(user: User = Depends(require_job_seeker), db: Session = Depends(get_db)):
    seeker = user.job_seeker
    old, seeker.photo_url = seeker.photo_url, None
    db.commit()
    delete_media(old)
    return seeker


# ---------------------------- Работодатель -------------------------------- #
@router.put("/profile/employer", response_model=EmployerOut, summary="Изменить профиль компании")
def update_employer(data: EmployerIn, user: User = Depends(require_employer), db: Session = Depends(get_db)):
    check_refs(db, city_id=data.city_id, industry_id=data.industry_id)
    employer = user.employer
    values = data.model_dump()
    values["website"] = str(data.website) if data.website else None
    for field, value in values.items():
        setattr(employer, field, value)
    db.commit()
    db.refresh(employer)
    return employer


@router.post("/profile/employer/logo", response_model=EmployerOut, summary="Загрузить логотип компании")
async def upload_logo(file: UploadFile = File(...), user: User = Depends(require_employer), db: Session = Depends(get_db)):
    employer = user.employer
    url = await save_image(file, "logos")
    old, employer.logo_url = employer.logo_url, url
    db.commit()
    delete_media(old)
    db.refresh(employer)
    return employer


@router.delete("/profile/employer/logo", response_model=EmployerOut, summary="Удалить логотип")
def delete_logo(user: User = Depends(require_employer), db: Session = Depends(get_db)):
    employer = user.employer
    old, employer.logo_url = employer.logo_url, None
    db.commit()
    delete_media(old)
    return employer


# ---------------------------- Публичный профиль компании ------------------ #
@router.get("/companies/{employer_id}", summary="Публичный профиль компании и её открытые вакансии")
def company(employer_id: int, db: Session = Depends(get_db)):
    employer = get_or_404(db, Employer, employer_id, "Компания не найдена")
    if employer.user.is_blocked:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Компания не найдена")
    vacancies = db.scalars(
        select(Vacancy)
        .where(Vacancy.employer_id == employer.id, Vacancy.status == VacancyStatus.PUBLISHED)
        .order_by(Vacancy.published_at.desc())
    ).all()
    return {
        "company": EmployerOut.model_validate(employer),
        "vacancies": [VacancyListItem.model_validate(v) for v in vacancies],
    }
