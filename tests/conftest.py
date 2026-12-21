"""Общие фикстуры тестов.

По умолчанию тесты идут на SQLite в памяти. Чтобы прогнать их на PostgreSQL,
задайте TEST_DATABASE_URL, например:
    TEST_DATABASE_URL=postgresql+psycopg2://postgres:postgres@localhost:5433/jobcraft_test pytest
"""
import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import tempfile

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-jobcraft-tests-only")
os.environ["MEDIA_DIR"] = tempfile.mkdtemp(prefix="jobcraft-media-")
os.environ["BCRYPT_ROUNDS"] = "4"

from app import models  # noqa: E402,F401
from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", "sqlite://")

if TEST_DATABASE_URL.startswith("sqlite"):
    engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False}, poolclass=StaticPool)

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn, _):
        dbapi_conn.execute("PRAGMA foreign_keys=ON")
        # Встроенный lower() в SQLite не понимает кириллицу — подменяем на Python-версию
        dbapi_conn.create_function("lower", 1, lambda v: v.lower() if isinstance(v, str) else v, deterministic=True)
else:
    engine = create_engine(TEST_DATABASE_URL)

TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture(autouse=True)
def _schema():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def db():
    with TestingSession() as session:
        yield session


@pytest.fixture(autouse=True)
def _background_sessions(monkeypatch):
    from app.services import notifications

    monkeypatch.setattr(notifications, "session_factory", TestingSession)


@pytest.fixture
def client(db):
    def _get_db():
        with TestingSession() as session:
            yield session

    app.dependency_overrides[get_db] = _get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def last_code(to: str) -> str:
    """Последний одноразовый код, «отправленный» на адрес/телефон (из OUTBOX)."""
    import re

    from app.services.messaging import OUTBOX

    for msg in reversed(OUTBOX):
        if msg["to"] == to:
            return re.search(r"код: (\d{6})", msg["body"]).group(1)
    raise AssertionError(f"Код для {to} не отправлялся")


def register(client, role="job_seeker", email=None, phone=None, password="Secret123", verify=True):
    payload = {"password": password, "role": role}
    if email:
        payload["email"] = email
    if phone:
        payload["phone"] = phone
    r = client.post("/api/auth/register", json=payload)
    if verify and r.status_code == 201 and r.json().get("verification_required"):
        login = email.lower() if email else r_phone(phone)
        v = client.post("/api/auth/verify", json={"login": login, "code": last_code(login)})
        assert v.status_code == 200, v.text
        client.cookies.clear()
    return r


def r_phone(phone: str) -> str:
    from app.schemas.auth import normalize_phone

    return normalize_phone(phone)


def login_headers(client, login, password="Secret123") -> dict:
    r = client.post("/api/auth/login", json={"login": login, "password": password})
    assert r.status_code == 200, r.text
    client.cookies.clear()  # в тестах работаем через заголовок Authorization
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def make_user(client, role="job_seeker", email=None) -> dict:
    email = email or f"{role}-{os.urandom(3).hex()}@example.com"
    r = register(client, role=role, email=email)
    assert r.status_code == 201, r.text
    return login_headers(client, email)


def make_admin(db, client, email="admin@example.com") -> dict:
    from app.routers.auth import create_user

    create_user(db, email=email, phone=None, password="Secret123", role="admin", is_verified=True)
    db.commit()
    return login_headers(client, email)


def seed_dirs(db):
    from app.models import City, Industry, Skill

    db.add_all([City(name="Алматы"), City(name="Астана"), Industry(name="IT"), Skill(name="Python")])
    db.commit()


def fill_employer(client, headers, name="ООО Ромашка"):
    r = client.put("/api/profile/employer", headers=headers, json={"company_name": name, "website": "romashka.kz"})
    assert r.status_code == 200, r.text
    return r.json()


RESUME = {
    "desired_position": "Python-разработчик",
    "desired_salary": 500000,
    "currency": "KZT",
    "city_id": 1,
    "schedule": "remote",
    "employment_type": "full",
    "experience_level": "1_3",
    "about": "Люблю FastAPI",
    "skills": ["python", "FastAPI", "Python"],
    "experiences": [{"company": "Kaspi", "position": "Junior", "start_date": "2022-01-01", "end_date": "2024-01-01"}],
    "educations": [{"institution": "КазНУ", "specialty": "Информатика", "graduation_year": 2021}],
}

VACANCY = {
    "title": "Backend-разработчик",
    "city_id": 1,
    "industry_id": 1,
    "salary_min": 400000,
    "salary_max": 700000,
    "currency": "KZT",
    "schedule": "remote",
    "employment_type": "full",
    "required_experience": "1_3",
    "description": "Разработка API на FastAPI и PostgreSQL",
    "skills": ["Python", "PostgreSQL"],
}


def publish(client, admin_headers, kind, obj_id):
    r = client.post(f"/api/admin/moderation/{kind}/{obj_id}/approve", headers=admin_headers)
    assert r.status_code == 200, r.text


def published_vacancy(client, employer, admin, **overrides) -> int:
    r = client.post("/api/my/vacancies", headers=employer, json={**VACANCY, **overrides})
    assert r.status_code == 201, r.text
    publish(client, admin, "vacancies", r.json()["id"])
    return r.json()["id"]


def published_resume(client, seeker, admin, **overrides) -> int:
    r = client.post("/api/my/resumes", headers=seeker, json={**RESUME, **overrides})
    assert r.status_code == 201, r.text
    rid = r.json()["id"]
    client.post(f"/api/my/resumes/{rid}/submit", headers=seeker)
    publish(client, admin, "resumes", rid)
    return rid
