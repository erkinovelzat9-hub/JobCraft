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

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-jobcraft-tests-only")

from app import models  # noqa: E402,F401
from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", "sqlite://")

if TEST_DATABASE_URL.startswith("sqlite"):
    engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False}, poolclass=StaticPool)

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn, _):
        dbapi_conn.execute("PRAGMA foreign_keys=ON")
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


@pytest.fixture
def client(db):
    def _get_db():
        with TestingSession() as session:
            yield session

    app.dependency_overrides[get_db] = _get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def register(client, role="job_seeker", email=None, phone=None, password="Secret123"):
    payload = {"password": password, "role": role}
    if email:
        payload["email"] = email
    if phone:
        payload["phone"] = phone
    return client.post("/api/auth/register", json=payload)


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
