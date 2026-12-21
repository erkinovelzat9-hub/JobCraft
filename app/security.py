"""Хеширование паролей, JWT (AuthX) и проверка ролей."""
from datetime import timedelta

import bcrypt
from authx import AuthX, AuthXConfig, TokenPayload
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app import config
from app.database import get_db
from app.enums import Role
from app.models import User

# bcrypt учитывает только первые 72 байта пароля, поэтому длиннее не принимаем.
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_BYTES = 72


def password_problems(password: str) -> list[str]:
    """Вернуть список нарушенных правил пароля (пустой список — пароль подходит)."""
    problems = []
    if len(password) < PASSWORD_MIN_LENGTH:
        problems.append(f"не короче {PASSWORD_MIN_LENGTH} символов")
    if len(password.encode("utf-8")) > PASSWORD_MAX_BYTES:
        problems.append(f"не длиннее {PASSWORD_MAX_BYTES} байт")
    if not any(ch.isalpha() for ch in password):
        problems.append("хотя бы одна буква")
    if not any(ch.isdigit() for ch in password):
        problems.append("хотя бы одна цифра")
    if password != password.strip():
        problems.append("без пробелов в начале и в конце")
    return problems


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=config.BCRYPT_ROUNDS)).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    raw = password.encode("utf-8")
    if len(raw) > PASSWORD_MAX_BYTES:
        return False
    try:
        return bcrypt.checkpw(raw, password_hash.encode("ascii"))
    except ValueError:
        return False


auth_config = AuthXConfig(
    JWT_SECRET_KEY=config.JWT_SECRET_KEY,
    JWT_TOKEN_LOCATION=["headers", "cookies"],
    JWT_COOKIE_SECURE=config.JWT_COOKIE_SECURE,
    JWT_COOKIE_SAMESITE="lax",
    JWT_COOKIE_CSRF_PROTECT=True,
    JWT_ACCESS_TOKEN_EXPIRES=timedelta(minutes=config.JWT_ACCESS_TOKEN_MINUTES),
)
auth = AuthX(config=auth_config)


def get_current_user(
    payload: TokenPayload = Depends(auth.access_token_required),
    db: Session = Depends(get_db),
) -> User:
    try:
        user_id = int(payload.sub)
    except (TypeError, ValueError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Недействительный токен")
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Пользователь не найден")
    if user.is_blocked:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Аккаунт заблокирован")
    return user


async def get_optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    """Текущий пользователь или None для гостя (для публичных страниц)."""
    try:
        payload = await auth.access_token_required(request)
        user = db.get(User, int(payload.sub))
    except Exception:
        return None
    if user is None or user.is_blocked:
        return None
    return user


def require_roles(*roles: Role):
    """Зависимость FastAPI: пускает только пользователей с указанными ролями."""
    allowed = {r.value for r in roles}

    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Недостаточно прав для этого действия")
        return user

    return checker


require_job_seeker = require_roles(Role.JOB_SEEKER)
require_employer = require_roles(Role.EMPLOYER)
require_admin = require_roles(Role.ADMIN)
