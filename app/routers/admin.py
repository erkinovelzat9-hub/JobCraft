"""Панель администратора: модерация, пользователи, справочники (ТЗ 4.1.6)."""
from datetime import datetime
from typing import Annotated, Literal, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from pydantic import AfterValidator, BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.enums import ResponseStatus, ResumeStatus, Role, VacancyStatus
from app.models import Employer, JobSeeker, Resume, Response, User, Vacancy
from app.routers.directories import DIRECTORIES, DirectoryName
from app.schemas.common import DirectoryItem
from app.schemas.resumes import ResumeListItem
from app.schemas.vacancies import RejectIn, VacancyListItem
from app.security import require_admin
from app.services import notifications
from app.services.common import get_or_404

router = APIRouter(prefix="/api/admin", tags=["Администрирование"])

Kind = Literal["resumes", "vacancies"]
MODELS = {"resumes": (Resume, ResumeStatus, ResumeListItem), "vacancies": (Vacancy, VacancyStatus, VacancyListItem)}


# ------------------------------- Статистика -------------------------------- #
@router.get("/stats", summary="Сводка для панели администратора")
def stats(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    def count(stmt):
        return db.scalar(select(func.count()).select_from(stmt.subquery())) or 0

    return {
        "users": count(select(User.id)),
        "job_seekers": count(select(User.id).where(User.role == Role.JOB_SEEKER)),
        "employers": count(select(User.id).where(User.role == Role.EMPLOYER)),
        "blocked": count(select(User.id).where(User.is_blocked.is_(True))),
        "resumes_published": count(select(Resume.id).where(Resume.status == ResumeStatus.PUBLISHED)),
        "vacancies_published": count(select(Vacancy.id).where(Vacancy.status == VacancyStatus.PUBLISHED)),
        "resumes_moderation": count(select(Resume.id).where(Resume.status == ResumeStatus.MODERATION)),
        "vacancies_moderation": count(select(Vacancy.id).where(Vacancy.status == VacancyStatus.MODERATION)),
        "responses": count(select(Response.id).where(Response.status != ResponseStatus.WITHDRAWN)),
    }


# -------------------------------- Модерация -------------------------------- #
@router.get("/moderation/{kind}", summary="Очередь модерации")
def moderation_queue(kind: Kind, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    model, statuses, schema = MODELS[kind]
    items = db.scalars(
        select(model).where(model.status == statuses.MODERATION).order_by(model.updated_at)
    ).all()
    return [schema.model_validate(i) for i in items]


def _moderate(db: Session, kind: str, obj_id: int):
    model, statuses, _ = MODELS[kind]
    obj = get_or_404(db, model, obj_id)
    if obj.status != statuses.MODERATION:
        raise HTTPException(status.HTTP_409_CONFLICT, "Объект не находится на модерации")
    return obj, statuses


@router.post("/moderation/{kind}/{obj_id}/approve", summary="Одобрить и опубликовать")
def approve(kind: Kind, obj_id: int, background: BackgroundTasks,
            admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    obj, statuses = _moderate(db, kind, obj_id)
    obj.status = statuses.PUBLISHED
    obj.rejection_reason = None
    obj.published_at = datetime.now()
    db.commit()
    background.add_task(notifications.moderation_result, kind, obj.id)
    return {"id": obj.id, "status": obj.status}


@router.post("/moderation/{kind}/{obj_id}/reject", summary="Отклонить с обязательным указанием причины")
def reject(kind: Kind, obj_id: int, data: RejectIn, background: BackgroundTasks,
           admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    obj, statuses = _moderate(db, kind, obj_id)
    obj.status = statuses.REJECTED
    obj.rejection_reason = data.reason
    db.commit()
    background.add_task(notifications.moderation_result, kind, obj.id)
    return {"id": obj.id, "status": obj.status, "reason": obj.rejection_reason}


# ------------------------------- Пользователи ------------------------------ #
class AdminUserOut(BaseModel):
    id: int
    email: Optional[str]
    phone: Optional[str]
    role: str
    is_verified: bool
    is_blocked: bool
    blocked_reason: Optional[str]
    created_at: datetime
    name: Optional[str] = None


class BlockIn(BaseModel):
    reason: Annotated[str, Field(min_length=3, max_length=2000), AfterValidator(lambda v: v.strip())]


def _user_out(u: User) -> AdminUserOut:
    out = AdminUserOut.model_validate(u, from_attributes=True)
    if u.job_seeker:
        out.name = " ".join(filter(None, [u.job_seeker.last_name, u.job_seeker.first_name])) or None
    elif u.employer:
        out.name = u.employer.company_name or None
    return out


@router.get("/users", summary="Список пользователей с поиском и фильтрами")
def users(
    q: Optional[str] = Query(None, max_length=100),
    role: Optional[Role] = None,
    blocked: Optional[bool] = None,
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    stmt = (
        select(User)
        .outerjoin(JobSeeker, JobSeeker.user_id == User.id)
        .outerjoin(Employer, Employer.user_id == User.id)
    )
    if q:
        term = q.strip()
        stmt = stmt.where(or_(
            User.email.icontains(term, autoescape=True), User.phone.icontains(term, autoescape=True),
            JobSeeker.last_name.icontains(term, autoescape=True), JobSeeker.first_name.icontains(term, autoescape=True),
            Employer.company_name.icontains(term, autoescape=True),
        ))
    if role:
        stmt = stmt.where(User.role == role)
    if blocked is not None:
        stmt = stmt.where(User.is_blocked.is_(blocked))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(stmt.order_by(User.created_at.desc(), User.id.desc()).offset((page - 1) * per_page).limit(per_page)).all()
    return {"items": [_user_out(u) for u in items], "total": total, "page": page, "pages": max(1, -(-total // per_page))}


@router.post("/users/{user_id}/block", response_model=AdminUserOut, summary="Заблокировать пользователя")
def block_user(user_id: int, data: BlockIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    user = get_or_404(db, User, user_id, "Пользователь не найден")
    if user.role == Role.ADMIN:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Администратора заблокировать нельзя")
    user.is_blocked = True
    user.blocked_reason = data.reason
    db.commit()
    return _user_out(user)


@router.post("/users/{user_id}/unblock", response_model=AdminUserOut, summary="Разблокировать пользователя")
def unblock_user(user_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    user = get_or_404(db, User, user_id, "Пользователь не найден")
    user.is_blocked = False
    user.blocked_reason = None
    db.commit()
    return _user_out(user)


# ------------------------------- Справочники ------------------------------- #
class DirectoryIn(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=100), AfterValidator(lambda v: " ".join(v.split()))]


def _save(db: Session, obj) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Такое значение уже есть в справочнике")


def _check_unique(db: Session, model, name: str, exclude_id: int | None = None) -> None:
    stmt = select(model.id).where(func.lower(model.name) == name.lower())
    if exclude_id:
        stmt = stmt.where(model.id != exclude_id)
    if db.scalar(stmt):
        raise HTTPException(status.HTTP_409_CONFLICT, "Такое значение уже есть в справочнике")


@router.post("/directories/{name}", response_model=DirectoryItem, status_code=201, summary="Добавить значение справочника")
def add_directory_item(name: DirectoryName, data: DirectoryIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    model = DIRECTORIES[name]
    _check_unique(db, model, data.name)
    obj = model(name=data.name)
    db.add(obj)
    _save(db, obj)
    return obj


@router.put("/directories/{name}/{item_id}", response_model=DirectoryItem, summary="Переименовать значение справочника")
def rename_directory_item(name: DirectoryName, item_id: int, data: DirectoryIn,
                          admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    model = DIRECTORIES[name]
    obj = get_or_404(db, model, item_id)
    _check_unique(db, model, data.name, exclude_id=item_id)
    obj.name = data.name
    _save(db, obj)
    return obj


@router.delete("/directories/{name}/{item_id}", status_code=204, summary="Удалить значение справочника")
def delete_directory_item(name: DirectoryName, item_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    obj = get_or_404(db, DIRECTORIES[name], item_id)
    db.delete(obj)
    db.commit()
