import os
import secrets

from authx import AuthX, AuthXConfig
from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from passlib.context import CryptContext
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User

app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

config = AuthXConfig(
    JWT_SECRET_KEY=os.getenv("JWT_SECRET_KEY") or secrets.token_urlsafe(32),
    JWT_TOKEN_LOCATION=["cookies"],
    JWT_COOKIE_SECURE=os.getenv("JWT_COOKIE_SECURE", "false").lower() == "true",
)

auth = AuthX(config=config)
auth.handle_errors(app)


class UserRegisterSchema(BaseModel):
    email: EmailStr
    password: str
    role: str = "job_seeker"


class UserLoginSchema(BaseModel):
    email: EmailStr
    password: str


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


@app.get("/")
def read_index():
    return FileResponse("static/index.html")


@app.get("/dashboard")
def read_dashboard():
    return FileResponse("static/dashboard.html")


@app.post("/register", status_code=201)
def register(user_data: UserRegisterSchema, db: Session = Depends(get_db)):
    existing_user = db.query(User).filter(User.email == user_data.email).first()
    if existing_user:
        raise HTTPException(
            status_code=400,
            detail="Пользователь с таким email уже зарегистрирован.",
        )

    new_user = User(
        email=user_data.email,
        password_hash=hash_password(user_data.password),
        role=user_data.role,
        is_blocked=False,
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return {"message": "Регистрация прошла успешно", "user_id": new_user.id}


@app.post("/login")
def login(creds: UserLoginSchema, response: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == creds.email).first()

    if not user or not verify_password(creds.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Неверный email или пароль")

    if user.is_blocked:
        raise HTTPException(status_code=403, detail="Аккаунт заблокирован.")

    token = auth.create_access_token(uid=str(user.id))
    auth.set_access_cookies(token, response)

    return {"message": "Успешная авторизация"}


@app.post("/logout")
def logout(response: Response):
    auth.unset_access_cookies(response)
    return {"message": "Успешный выход"}


@app.get("/protected", dependencies=[Depends(auth.access_token_required)])
def protected():
    return {"message": "Доступ разрешён! Вы успешно вошли в систему JobCraft."}
