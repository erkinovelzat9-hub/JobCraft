from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.enums import ResumeStatus, Role
from app.models import FavoriteResume, Resume, ResumeEducation, ResumeExperience, User
from app.schemas.resumes import Contacts, ResumeIn, ResumeListItem, ResumeOut
from app.security import get_current_user, require_job_seeker
from app.services.access import can_view_resume, resume_contacts
from app.services.common import check_refs, get_or_404, resolve_skills

router = APIRouter(prefix="/api", tags=["Резюме"])

MAX_RESUMES = 20

# Переходы статусов, доступные владельцу резюме: действие -> (из каких статусов, в какой)
TRANSITIONS: dict[str, tuple[set[str], str]] = {
    "submit": ({ResumeStatus.DRAFT, ResumeStatus.REJECTED}, ResumeStatus.MODERATION),
    "hide": ({ResumeStatus.PUBLISHED}, ResumeStatus.HIDDEN),
    "show": ({ResumeStatus.HIDDEN}, ResumeStatus.PUBLISHED),
    "archive": (
        {ResumeStatus.DRAFT, ResumeStatus.MODERATION, ResumeStatus.PUBLISHED, ResumeStatus.REJECTED, ResumeStatus.HIDDEN},
        ResumeStatus.ARCHIVED,
    ),
    "restore": ({ResumeStatus.ARCHIVED}, ResumeStatus.DRAFT),
}


def serialize_resume(db: Session, resume: Resume, user: User) -> ResumeOut:
    out = ResumeOut.model_validate(resume)
    contacts, reason = resume_contacts(db, resume, user)
    out.contacts = Contacts(**contacts) if contacts else None
    out.contacts_hidden_reason = reason
    out.is_owner = user.role == Role.JOB_SEEKER and resume.job_seeker.user_id == user.id
    if user.role == Role.EMPLOYER:
        out.is_favorite = db.get(FavoriteResume, (user.employer.id, resume.id)) is not None
    return out


def own_resume(db: Session, resume_id: int, user: User) -> Resume:
    resume = get_or_404(db, Resume, resume_id, "Резюме не найдено")
    if resume.job_seeker_id != user.job_seeker.id:
        # Не раскрываем существование чужих резюме
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Резюме не найдено")
    return resume


def apply_resume_data(db: Session, resume: Resume, data: ResumeIn) -> None:
    check_refs(db, city_id=data.city_id, industry_id=data.industry_id)
    simple = data.model_dump(exclude={"skills", "experiences", "educations"})
    for field, value in simple.items():
        setattr(resume, field, value)
    resume.skills = resolve_skills(db, data.skills)
    resume.experiences = [ResumeExperience(**e.model_dump()) for e in data.experiences]
    resume.educations = [ResumeEducation(**e.model_dump()) for e in data.educations]


@router.get("/my/resumes", response_model=list[ResumeListItem], summary="Мои резюме")
def my_resumes(user: User = Depends(require_job_seeker), db: Session = Depends(get_db)):
    return db.scalars(
        select(Resume).where(Resume.job_seeker_id == user.job_seeker.id).order_by(Resume.updated_at.desc())
    ).all()


@router.post("/my/resumes", response_model=ResumeOut, status_code=201, summary="Создать резюме (черновик)")
def create_resume(data: ResumeIn, user: User = Depends(require_job_seeker), db: Session = Depends(get_db)):
    count = db.scalar(select(func.count()).select_from(Resume).where(Resume.job_seeker_id == user.job_seeker.id))
    if count >= MAX_RESUMES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Можно создать не больше {MAX_RESUMES} резюме")
    resume = Resume(job_seeker=user.job_seeker, status=ResumeStatus.DRAFT)
    db.add(resume)
    apply_resume_data(db, resume, data)
    db.commit()
    db.refresh(resume)
    return serialize_resume(db, resume, user)


@router.put("/my/resumes/{resume_id}", response_model=ResumeOut, summary="Изменить резюме")
def update_resume(resume_id: int, data: ResumeIn, user: User = Depends(require_job_seeker), db: Session = Depends(get_db)):
    resume = own_resume(db, resume_id, user)
    if resume.status == ResumeStatus.ARCHIVED:
        raise HTTPException(status.HTTP_409_CONFLICT, "Резюме в архиве. Восстановите его, чтобы редактировать")
    apply_resume_data(db, resume, data)
    # Изменённое опубликованное резюме снова проходит модерацию
    if resume.status in (ResumeStatus.PUBLISHED, ResumeStatus.HIDDEN):
        resume.status = ResumeStatus.MODERATION
    db.commit()
    db.refresh(resume)
    return serialize_resume(db, resume, user)


@router.post("/my/resumes/{resume_id}/{action}", response_model=ResumeOut, summary="Сменить статус резюме")
def change_resume_status(
    resume_id: int,
    action: Literal["submit", "hide", "show", "archive", "restore"],
    user: User = Depends(require_job_seeker),
    db: Session = Depends(get_db),
):
    resume = own_resume(db, resume_id, user)
    allowed_from, target = TRANSITIONS[action]
    if resume.status not in allowed_from:
        raise HTTPException(status.HTTP_409_CONFLICT, "Это действие недоступно для резюме в текущем статусе")
    resume.status = target
    if action == "submit":
        resume.rejection_reason = None
    db.commit()
    db.refresh(resume)
    return serialize_resume(db, resume, user)


@router.delete("/my/resumes/{resume_id}", status_code=204, summary="Удалить резюме")
def delete_resume(resume_id: int, user: User = Depends(require_job_seeker), db: Session = Depends(get_db)):
    db.delete(own_resume(db, resume_id, user))
    db.commit()


@router.get("/resumes/{resume_id}", response_model=ResumeOut, summary="Просмотр резюме")
def get_resume(resume_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    resume = get_or_404(db, Resume, resume_id, "Резюме не найдено")
    if not can_view_resume(db, resume, user):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Резюме не найдено")
    return serialize_resume(db, resume, user)
