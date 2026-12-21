from tests.conftest import login_headers, make_admin, register


def test_register_and_login_by_email(client):
    r = register(client, email="Seeker@Example.com")
    assert r.status_code == 201
    headers = login_headers(client, "seeker@example.com")
    me = client.get("/api/auth/me", headers=headers).json()
    assert me["email"] == "seeker@example.com"
    assert me["role"] == "job_seeker"


def test_register_and_login_by_phone(client):
    r = register(client, phone="+7 (701) 123-45-67", role="employer")
    assert r.status_code == 201, r.text
    headers = login_headers(client, "+7 701 123 45 67")
    assert client.get("/api/auth/me", headers=headers).json()["phone"] == "+77011234567"


def test_cannot_register_as_admin(client):
    r = register(client, email="evil@example.com", role="admin")
    assert r.status_code == 422


def test_long_role_is_validation_error_not_500(client):
    r = register(client, email="x@example.com", role="x" * 50)
    assert r.status_code == 422


def test_password_rules(client):
    assert register(client, email="a@example.com", password="short1").status_code == 422
    assert register(client, email="a@example.com", password="onlyletters").status_code == 422
    assert register(client, email="a@example.com", password="12345678").status_code == 422
    # Больше 72 байт — понятная ошибка 422, а не 500
    r = register(client, email="a@example.com", password="Пароль1" * 12)
    assert r.status_code == 422
    assert "72" in r.json()["detail"]


def test_email_or_phone_required(client):
    r = client.post("/api/auth/register", json={"password": "Secret123"})
    assert r.status_code == 422


def test_duplicate_email(client):
    assert register(client, email="dup@example.com").status_code == 201
    assert register(client, email="DUP@example.com").status_code == 409


def test_wrong_password(client):
    register(client, email="u@example.com")
    r = client.post("/api/auth/login", json={"login": "u@example.com", "password": "Wrong1234"})
    assert r.status_code == 401
    r = client.post("/api/auth/login", json={"login": "u@example.com", "password": "x" * 150})
    assert r.status_code == 401


def test_me_requires_auth(client):
    assert client.get("/api/auth/me").status_code == 401


def test_blocked_user_cannot_login(client, db):
    from app.models import User

    register(client, email="b@example.com")
    user = db.query(User).filter_by(email="b@example.com").one()
    headers = login_headers(client, "b@example.com")
    user.is_blocked = True
    db.commit()
    assert client.post("/api/auth/login", json={"login": "b@example.com", "password": "Secret123"}).status_code == 403
    # Уже выданный токен тоже перестаёт работать
    assert client.get("/api/auth/me", headers=headers).status_code == 403


def test_profile_created_with_role(client, db):
    from app.models import User

    register(client, email="s@example.com")
    register(client, email="e@example.com", role="employer")
    assert db.query(User).filter_by(email="s@example.com").one().job_seeker is not None
    assert db.query(User).filter_by(email="e@example.com").one().employer is not None


def test_change_password(client):
    register(client, email="c@example.com")
    h = login_headers(client, "c@example.com")
    r = client.post("/api/auth/change-password", headers=h, json={"old_password": "Secret123", "new_password": "NewPass123"})
    assert r.status_code == 200
    login_headers(client, "c@example.com", "NewPass123")


def test_cookie_auth_requires_csrf(client):
    register(client, email="k@example.com")
    r = client.post("/api/auth/login", json={"login": "k@example.com", "password": "Secret123"})
    assert client.get("/api/auth/me").status_code == 200  # GET по cookie без CSRF
    body = {"old_password": "Secret123", "new_password": "NewPass123"}
    assert client.post("/api/auth/change-password", json=body).status_code == 401
    csrf = r.cookies.get("csrf_access_token") or client.cookies.get("csrf_access_token")
    assert client.post("/api/auth/change-password", json=body, headers={"X-CSRF-TOKEN": csrf}).status_code == 200


def test_admin_login(client, db):
    h = make_admin(db, client)
    assert client.get("/api/auth/me", headers=h).json()["role"] == "admin"
