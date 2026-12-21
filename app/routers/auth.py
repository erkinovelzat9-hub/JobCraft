from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.enums import Role
from app.models import Employer, JobSeeker, User
from app.schemas.auth import ChangePasswordIn, LoginIn, RegisterIn, UserOut, normalize_phone
from app.security import auth, get_current_user, hash_password, verify_password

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
        user = create_user(db, email=data.email, phone=data.phone, password=data.password, role=data.role)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Пользователь с таким e-mail или телефоном уже зарегистрирован")

    return {"message": "Регистрация прошла успешно", "user_id": user.id}


@router.post("/login", summary="Вход по e-mail или телефону и паролю")
def login(creds: LoginIn, response: Response, db: Session = Depends(get_db)):
    user = find_user_by_login(db, creds.login)
    if not user or not verify_password(creds.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Неверный логин или пароль")
    if user.is_blocked:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Аккаунт заблокирован")
    return issue_token(user, response)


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
