"""Одноразовые коды: подтверждение регистрации, сброс пароля, вход по коду."""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta
from urllib.parse import urlencode

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app import config
from app.enums import CodePurpose
from app.models import OneTimeCode, User
from app.services.messaging import send_email, send_sms

SUBJECTS = {
    CodePurpose.VERIFY: "Подтверждение регистрации",
    CodePurpose.RESET_PASSWORD: "Восстановление пароля",
    CodePurpose.LOGIN: "Код для входа",
}


def _hash(code: str) -> str:
    return hmac.new(config.JWT_SECRET_KEY.encode(), code.encode(), hashlib.sha256).hexdigest()


def _now() -> datetime:
    return datetime.now()


def channel_for(user: User, login: str | None) -> str:
    """Куда отправлять код: туда, что пользователь ввёл как логин; иначе e-mail, затем телефон."""
    if login and "@" not in login and user.phone:
        return "sms"
    return "email" if user.email else "sms"


def issue_code(db: Session, user: User, purpose: CodePurpose, channel: str) -> str:
    last = db.scalar(
        select(OneTimeCode).where(OneTimeCode.user_id == user.id, OneTimeCode.purpose == purpose)
        .order_by(OneTimeCode.created_at.desc(), OneTimeCode.id.desc()).limit(1)
    )
    if last and last.used_at is None and (_now() - last.created_at).total_seconds() < config.CODE_RESEND_SECONDS:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Код уже отправлен. Повторить можно через минуту")
    # Старые коды этого назначения больше не действуют
    db.execute(
        update(OneTimeCode)
        .where(OneTimeCode.user_id == user.id, OneTimeCode.purpose == purpose, OneTimeCode.used_at.is_(None))
        .values(used_at=_now())
    )
    code = f"{secrets.randbelow(10**6):06d}"
    db.add(OneTimeCode(
        user_id=user.id, purpose=purpose, code_hash=_hash(code),
        expires_at=_now() + timedelta(minutes=config.CODE_TTL_MINUTES), created_at=_now(),
    ))
    db.commit()

    login = user.email if channel == "email" else user.phone
    text = f"{SUBJECTS[purpose]} JobCraft. Ваш код: {code}. Код действует {config.CODE_TTL_MINUTES} минут."
    if channel == "email":
        if purpose == CodePurpose.VERIFY:
            link = f"{config.APP_BASE_URL}/?" + urlencode({"verify": 1, "login": login, "code": code})
            text += f"\n\nИли перейдите по ссылке: {link}"
        elif purpose == CodePurpose.RESET_PASSWORD:
            link = f"{config.APP_BASE_URL}/?" + urlencode({"reset": 1, "login": login, "code": code})
            text += f"\n\nИли перейдите по ссылке: {link}"
        text += "\n\nЕсли вы не запрашивали код, просто проигнорируйте это письмо."
        send_email(user.email, f"JobCraft: {SUBJECTS[purpose].lower()}", text)
    else:
        send_sms(user.phone, text)
    return code


def check_code(db: Session, user: User, purpose: CodePurpose, code: str) -> None:
    """Проверить код; при успехе пометить использованным, иначе выбросить 400."""
    otc = db.scalar(
        select(OneTimeCode).where(
            OneTimeCode.user_id == user.id, OneTimeCode.purpose == purpose, OneTimeCode.used_at.is_(None)
        ).order_by(OneTimeCode.id.desc()).limit(1)
    )
    error = HTTPException(status.HTTP_400_BAD_REQUEST, "Неверный или просроченный код")
    if otc is None or otc.expires_at < _now() or otc.attempts >= config.CODE_MAX_ATTEMPTS:
        raise error
    if not hmac.compare_digest(otc.code_hash, _hash(code.strip())):
        otc.attempts += 1
        db.commit()
        raise error
    otc.used_at = _now()
    db.commit()
