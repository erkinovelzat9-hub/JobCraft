from app.services.messaging import OUTBOX
from tests.conftest import last_code, register


def test_registration_requires_verification(client):
    r = register(client, email="new@example.com", verify=False)
    assert r.json()["verification_required"] is True and r.json()["channel"] == "email"
    r = client.post("/api/auth/login", json={"login": "new@example.com", "password": "Secret123"})
    assert r.status_code == 403 and r.json()["detail"]["code"] == "not_verified"
    assert client.post("/api/auth/verify", json={"login": "new@example.com", "code": "000000"}).status_code == 400
    r = client.post("/api/auth/verify", json={"login": "new@example.com", "code": last_code("new@example.com")})
    assert r.status_code == 200 and r.json()["access_token"]
    assert client.post("/api/auth/login", json={"login": "new@example.com", "password": "Secret123"}).status_code == 200


def test_verification_email_has_link(client):
    register(client, email="link@example.com", verify=False)
    msg = [m for m in OUTBOX if m["to"] == "link@example.com"][-1]
    assert "verify=1" in msg["body"] and "login=link%40example.com" in msg["body"]


def test_phone_registration_sends_sms(client):
    r = register(client, phone="+77010000001", verify=False)
    assert r.json()["channel"] == "sms"
    assert OUTBOX[-1]["channel"] == "sms" and OUTBOX[-1]["to"] == "+77010000001"


def test_code_is_single_use_and_attempts_limited(client):
    register(client, email="once@example.com", verify=False)
    code = last_code("once@example.com")
    for _ in range(5):
        assert client.post("/api/auth/verify", json={"login": "once@example.com", "code": "111111"}).status_code == 400
    # После 5 неудачных попыток даже верный код не принимается
    assert client.post("/api/auth/verify", json={"login": "once@example.com", "code": code}).status_code == 400


def test_resend_rate_limited(client):
    register(client, email="rate@example.com", verify=False)
    r = client.post("/api/auth/send-code", json={"login": "rate@example.com", "purpose": "verify"})
    assert r.status_code == 429


def test_send_code_does_not_reveal_users(client):
    r = client.post("/api/auth/send-code", json={"login": "nobody@example.com", "purpose": "reset_password"})
    assert r.status_code == 200


def test_password_reset(client):
    register(client, email="forgot@example.com")
    assert client.post("/api/auth/send-code", json={"login": "forgot@example.com", "purpose": "reset_password"}).status_code == 200
    code = last_code("forgot@example.com")
    r = client.post("/api/auth/password/reset", json={"login": "forgot@example.com", "code": code, "new_password": "weak"})
    assert r.status_code == 422
    r = client.post("/api/auth/password/reset", json={"login": "forgot@example.com", "code": code, "new_password": "Brand9New"})
    assert r.status_code == 200
    assert client.post("/api/auth/login", json={"login": "forgot@example.com", "password": "Brand9New"}).status_code == 200
    # Код использован — второй раз не сработает
    r = client.post("/api/auth/password/reset", json={"login": "forgot@example.com", "code": code, "new_password": "Other9Pass"})
    assert r.status_code == 400


def test_login_by_phone_code(client):
    register(client, phone="+7 702 000 00 02")
    r = client.post("/api/auth/send-code", json={"login": "+77020000002", "purpose": "login"})
    assert r.status_code == 200 and OUTBOX[-1]["channel"] == "sms"
    code = last_code("+77020000002")
    r = client.post("/api/auth/login/code", json={"login": "+7 (702) 000-00-02", "code": code})
    assert r.status_code == 200
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"}).status_code == 200


def test_blocked_user_cannot_use_codes(client, db):
    from app.models import User

    register(client, email="blk@example.com")
    db.query(User).filter_by(email="blk@example.com").one().is_blocked = True
    db.commit()
    OUTBOX.clear()
    client.post("/api/auth/send-code", json={"login": "blk@example.com", "purpose": "login"})
    assert not OUTBOX
