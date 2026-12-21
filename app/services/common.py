from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import City, Industry, Skill


def get_or_404(db: Session, model, obj_id: int, message: str = "Не найдено"):
    obj = db.get(model, obj_id)
    if obj is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, message)
    return obj


def check_refs(db: Session, *, city_id: int | None = None, industry_id: int | None = None) -> None:
    """Проверить, что указанные город и отрасль есть в справочниках."""
    if city_id is not None and db.get(City, city_id) is None:
        raise HTTPException(422, "Город не найден в справочнике")
    if industry_id is not None and db.get(Industry, industry_id) is None:
        raise HTTPException(422, "Отрасль не найдена в справочнике")


def resolve_skills(db: Session, names: list[str]) -> list[Skill]:
    """Найти навыки по названию (без учёта регистра); недостающие добавить в справочник."""
    if not names:
        return []
    lowered = {n.lower(): n for n in names}
    existing = {s.name.lower(): s for s in db.scalars(select(Skill).where(func.lower(Skill.name).in_(lowered)))}
    result = []
    for low, original in lowered.items():
        skill = existing.get(low)
        if skill is None:
            skill = Skill(name=original)
            db.add(skill)
        result.append(skill)
    db.flush()
    return result
