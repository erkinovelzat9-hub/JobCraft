from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import config
from app.database import get_db
from app.enums import CodePurpose, Role
from app.models import Employer, JobSeeker, User
from app.schemas.auth import (
    ChangePasswordIn,
    CodeLoginIn,
    LoginIn,
    RegisterIn,
    ResetPasswordIn,
    SendCodeIn,
    UserOut,
    normalize_phone,
)
from app.security import auth, get_current_user, hash_password, verify_password
from app.services.codes import channel_for, check_code, issue_code

router = APIRouter(prefix="/api/auth", tags=["Авторизация"])


def find_user_by_login(db: Session, login: str) -> User | None:
    login = login.strip()
    if "@" in login:
        return db.scalar(select(User).where(User.email == login.lower()))
    try:
        phone = normalize_phone(login)
    except ValueError:
        return None
    return db.scalar(select(User).where(User.phone == phone))


def create_user(db: Session, *, email, phone, password: str, role: str, is_verified=False) -> User:
    user = User(
        email=email,
        phone=phone,
        password_hash=hash_password(password),
        role=role,
        is_verified=is_verified,
    )
    if role == Role.JOB_SEEKER:
        user.job_seeker = JobSeeker(contact_email=email, contact_phone=phone)
    elif role == Role.EMPLOYER:
        user.employer = Employer()
    db.add(user)
    db.flush()
    return user


@router.post("/register", status_code=201, summary="Регистрация соискателя или работодателя")
def register(data: RegisterIn, db: Session = Depends(get_db)):
    conditions = []
    if data.email:
        conditions.append(User.email == data.email)
    if data.phone:
        conditions.append(User.phone == data.phone)
    if db.scalar(select(User.id).where(or_(*conditions))):
        raise HTTPException(status.HTTP_409_CONFLICT, "Пользователь с таким e-mail или телефоном уже зарегистрирован")

    try:
        user = create_user(
            db, email=data.email, phone=data.phone, password=data.password, role=data.role,
            is_verified=not config.REQUIRE_VERIFICATION,
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Пользователь с таким e-mail или телефоном уже зарегистрирован")

    result = {"message": "Регистрация прошла успешно", "user_id": user.id, "verification_required": False}
    if config.REQUIRE_VERIFICATION:
        channel = "email" if data.email else "sms"
        issue_code(db, user, CodePurpose.VERIFY, channel)
        result.update(
            verification_required=True,
            channel=channel,
            message="Мы отправили код подтверждения " + ("на e-mail" if channel == "email" else "в SMS"),
        )
    return result


@router.post("/login", summary="Вход по e-mail или телефону и паролю")
def login(creds: LoginIn, response: Response, db: Session = Depends(get_db)):
    user = find_user_by_login(db, creds.login)
    if not user or not verify_password(creds.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Неверный логин или пароль")
    if user.is_blocked:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Аккаунт заблокирован")
    if not user.is_verified:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            {"message": "Подтвердите e-mail или телефон кодом, который мы отправили при регистрации", "code": "not_verified"},
        )
    return issue_token(user, response)


@router.post("/send-code", summary="Отправить одноразовый код (подтверждение, вход, сброс пароля)")
def send_code(data: SendCodeIn, db: Session = Depends(get_db)):
    user = find_user_by_login(db, data.login)
    # Ответ одинаковый, чтобы нельзя было узнать, зарегистрирован ли адрес
    answer = {"message": "Если такой пользователь есть, мы отправили ему код"}
    if user is None or user.is_blocked:
        return answer
    purpose = CodePurpose(data.purpose)
    if purpose == CodePurpose.VERIFY and user.is_verified:
        return answer
    issue_code(db, user, purpose, channel_for(user, data.login))
    return answer


@router.post("/verify", summary="Подтвердить регистрацию кодом и войти")
def verify(data: CodeLoginIn, response: Response, db: Session = Depends(get_db)):
    user = _user_for_code(db, data.login)
    check_code(db, user, CodePurpose.VERIFY, data.code)
    user.is_verified = True
    db.commit()
    return issue_token(user, response)


@router.post("/login/code", summary="Вход по одноразовому коду из SMS или письма")
def login_by_code(data: CodeLoginIn, response: Response, db: Session = Depends(get_db)):
    user = _user_for_code(db, data.login)
    check_code(db, user, CodePurpose.LOGIN, data.code)
    if not user.is_verified:  # код пришёл на телефон/почту — значит, владелец подтверждён
        user.is_verified = True
        db.commit()
    return issue_token(user, response)


@router.post("/password/reset", summary="Сбросить пароль по коду")
def reset_password(data: ResetPasswordIn, db: Session = Depends(get_db)):
    user = _user_for_code(db, data.login)
    check_code(db, user, CodePurpose.RESET_PASSWORD, data.code)
    user.password_hash = hash_password(data.new_password)
    user.is_verified = True
    db.commit()
    return {"message": "Пароль изменён. Теперь можно войти с новым паролем"}


def _user_for_code(db: Session, login: str) -> User:
    user = find_user_by_login(db, login)
    if user is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Неверный или просроченный код")
    if user.is_blocked:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Аккаунт заблокирован")
    return user


def issue_token(user: User, response: Response) -> dict:
    token = auth.create_access_token(uid=str(user.id), data={"role": user.role})
    auth.set_access_cookies(token, response)
    return {"message": "Успешная авторизация", "access_token": token, "role": user.role}


@router.post("/logout", summary="Выход")
def logout(response: Response):
    auth.unset_access_cookies(response)
    return {"message": "Успешный выход"}


@router.get("/me", response_model=UserOut, summary="Текущий пользователь")
def me(user: User = Depends(get_current_user)):
    return user


@router.post("/change-password", summary="Смена пароля")
def change_password(data: ChangePasswordIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not verify_password(data.old_password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Текущий пароль указан неверно")
    user.password_hash = hash_password(data.new_password)
    db.commit()
    return {"message": "Пароль изменён"}
