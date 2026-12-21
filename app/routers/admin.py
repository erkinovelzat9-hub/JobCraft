from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.enums import ResumeStatus, VacancyStatus
from app.models import Resume, User, Vacancy
from app.schemas.resumes import ResumeListItem
from app.schemas.vacancies import RejectIn, VacancyListItem
from app.security import require_admin
from app.services.common import get_or_404

router = APIRouter(prefix="/api/admin", tags=["Администрирование"])

Kind = Literal["resumes", "vacancies"]
MODELS = {"resumes": (Resume, ResumeStatus, ResumeListItem), "vacancies": (Vacancy, VacancyStatus, VacancyListItem)}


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
def approve(kind: Kind, obj_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    obj, statuses = _moderate(db, kind, obj_id)
    obj.status = statuses.PUBLISHED
    obj.rejection_reason = None
    obj.published_at = datetime.now()
    db.commit()
    return {"id": obj.id, "status": obj.status}


@router.post("/moderation/{kind}/{obj_id}/reject", summary="Отклонить с указанием причины")
def reject(kind: Kind, obj_id: int, data: RejectIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    obj, statuses = _moderate(db, kind, obj_id)
    obj.status = statuses.REJECTED
    obj.rejection_reason = data.reason
    db.commit()
    return {"id": obj.id, "status": obj.status, "reason": obj.rejection_reason}
