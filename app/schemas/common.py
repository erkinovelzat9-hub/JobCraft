from datetime import date
from decimal import Decimal
from typing import Annotated, Optional

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field

from app.enums import Currency, EmploymentType, Experience, Schedule


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class DirectoryItem(ORM):
    id: int
    name: str


def _strip(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    v = v.strip()
    return v or None


def _clean_skills(items: list[str]) -> list[str]:
    seen, result = set(), []
    for item in items:
        name = " ".join(item.split())
        if name and name.lower() not in seen:
            seen.add(name.lower())
            result.append(name)
    return result


OptStr = Annotated[Optional[str], AfterValidator(_strip)]
ShortText = Annotated[Optional[str], Field(max_length=255), AfterValidator(_strip)]
LongText = Annotated[Optional[str], Field(max_length=10000), AfterValidator(_strip)]
Money = Annotated[Optional[Decimal], Field(ge=0, le=Decimal("9999999999"), max_digits=12, decimal_places=2)]
SkillList = Annotated[list[Annotated[str, Field(max_length=100)]], Field(max_length=30), AfterValidator(_clean_skills)]

SkillNames = Annotated[list[str], BeforeValidator(lambda v: [getattr(s, "name", s) for s in v])]

OptCurrency = Optional[Currency]
OptSchedule = Optional[Schedule]
OptEmployment = Optional[EmploymentType]
OptExperience = Optional[Experience]

__all__ = [
    "ORM", "DirectoryItem", "OptStr", "ShortText", "LongText", "Money", "SkillList", "SkillNames",
    "OptCurrency", "OptSchedule", "OptEmployment", "OptExperience", "date",
]
