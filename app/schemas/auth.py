import re
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.security import password_problems

PHONE_RE = re.compile(r"^\+?\d{10,15}$")


def normalize_phone(value: str) -> str:
    cleaned = re.sub(r"[\s()\-]", "", value)
    if not PHONE_RE.match(cleaned):
        raise ValueError("Телефон должен содержать от 10 до 15 цифр, например +77011234567")
    return cleaned if cleaned.startswith("+") else "+" + cleaned


def check_password(value: str) -> str:
    problems = password_problems(value)
    if problems:
        raise ValueError("Пароль должен быть: " + ", ".join(problems))
    return value


class RegisterIn(BaseModel):
    email: Optional[EmailStr] = Field(default=None, max_length=255)
    phone: Optional[str] = Field(default=None, max_length=32)
    password: str = Field(max_length=200)
    # Администратора нельзя создать через регистрацию — только через CLI.
    role: Literal["job_seeker", "employer"] = "job_seeker"

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: Optional[str]) -> Optional[str]:
        return normalize_phone(v) if v else None

    @field_validator("password")
    @classmethod
    def _password(cls, v: str) -> str:
        return check_password(v)

    @field_validator("email")
    @classmethod
    def lower_email(cls, v: Optional[str]) -> Optional[str]:
        return v.lower() if v else v

    @model_validator(mode="after")
    def need_login(self):
        if not self.email and not self.phone:
            raise ValueError("Укажите e-mail или номер телефона")
        return self


class LoginIn(BaseModel):
    login: str = Field(min_length=3, max_length=255, description="E-mail или номер телефона")
    password: str = Field(max_length=200)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: Optional[str]
    phone: Optional[str]
    role: str
    is_verified: bool
    is_blocked: bool
    created_at: datetime


class ChangePasswordIn(BaseModel):
    old_password: str = Field(max_length=200)
    new_password: str = Field(max_length=200)

    @field_validator("new_password")
    @classmethod
    def _password(cls, v: str) -> str:
        return check_password(v)


class SendCodeIn(BaseModel):
    login: str = Field(min_length=3, max_length=255, description="E-mail или номер телефона")
    purpose: Literal["verify", "login", "reset_password"]


class CodeLoginIn(BaseModel):
    login: str = Field(min_length=3, max_length=255)
    code: str = Field(min_length=4, max_length=10)


class ResetPasswordIn(CodeLoginIn):
    new_password: str = Field(max_length=200)

    @field_validator("new_password")
    @classmethod
    def _password(cls, v: str) -> str:
        return check_password(v)
