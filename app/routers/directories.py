from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import City, Industry, Skill
from app.schemas.common import DirectoryItem

router = APIRouter(prefix="/api/directories", tags=["Справочники"])

DIRECTORIES = {"cities": City, "industries": Industry, "skills": Skill}
DirectoryName = Literal["cities", "industries", "skills"]


@router.get("/{name}", response_model=list[DirectoryItem], summary="Значения справочника")
def list_directory(name: DirectoryName, q: str | None = Query(None, max_length=100), db: Session = Depends(get_db)):
    model = DIRECTORIES[name]
    stmt = select(model).order_by(model.name)
    if q:
        stmt = stmt.where(model.name.icontains(q.strip(), autoescape=True)).limit(20)
    return db.scalars(stmt).all()
