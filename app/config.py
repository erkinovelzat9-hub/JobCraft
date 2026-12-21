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

# Подтверждение регистрации одноразовым кодом
REQUIRE_VERIFICATION = _bool("REQUIRE_VERIFICATION", True)
CODE_TTL_MINUTES = int(os.getenv("CODE_TTL_MINUTES", "15"))
CODE_MAX_ATTEMPTS = int(os.getenv("CODE_MAX_ATTEMPTS", "5"))
CODE_RESEND_SECONDS = int(os.getenv("CODE_RESEND_SECONDS", "60"))

# Почта. Без SMTP_HOST письма пишутся в журнал (режим разработки).
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM", "JobCraft <no-reply@jobcraft.local>")
SMTP_STARTTLS = _bool("SMTP_STARTTLS", True)
SMTP_SSL = _bool("SMTP_SSL", False)

# SMS. Без SMS_GATEWAY_URL сообщения пишутся в журнал.
SMS_GATEWAY_URL = os.getenv("SMS_GATEWAY_URL", "")
SMS_GATEWAY_TOKEN = os.getenv("SMS_GATEWAY_TOKEN", "")
