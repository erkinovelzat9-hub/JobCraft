"""Настройки приложения, читаемые из переменных окружения (.env)."""
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


APP_ENV = os.getenv("APP_ENV", "development")
APP_BASE_URL = os.getenv("APP_BASE_URL", "http://localhost:8000").rstrip("/")

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY") or secrets.token_urlsafe(32)
JWT_COOKIE_SECURE = _bool("JWT_COOKIE_SECURE", False)
JWT_ACCESS_TOKEN_MINUTES = int(os.getenv("JWT_ACCESS_TOKEN_MINUTES", "720"))

STATIC_DIR = BASE_DIR / "static"
MEDIA_DIR = Path(os.getenv("MEDIA_DIR", str(BASE_DIR / "media")))
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "5"))
BCRYPT_ROUNDS = int(os.getenv("BCRYPT_ROUNDS", "12"))
