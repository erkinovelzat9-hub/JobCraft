from app.services.messaging import OUTBOX
from tests.conftest import (
    RESUME, fill_employer, make_admin, make_user, published_resume, published_vacancy, register, seed_dirs,
)


def test_admin_only(client, db):
    seeker = make_user(client)
    for url in ("/api/admin/stats", "/api/admin/users", "/api/admin/moderation/resumes"):
        assert client.get(url, headers=seeker).status_code == 403
        assert client.get(url).status_code == 401


def test_block_and_unblock(client, db):
    admin = make_admin(db, client)
    seeker = make_user(client, email="victim@example.com")
    users = client.get("/api/admin/users?q=victim", headers=admin).json()
    assert users["total"] == 1
    uid = users["items"][0]["id"]
    assert client.post(f"/api/admin/users/{uid}/block", headers=admin, json={"reason": ""}).status_code == 422
    r = client.post(f"/api/admin/users/{uid}/block", headers=admin, json={"reason": "Спам"})
    assert r.json()["is_blocked"] is True
    assert client.get("/api/auth/me", headers=seeker).status_code == 403
    assert client.get("/api/admin/users?blocked=true", headers=admin).json()["total"] == 1
    client.post(f"/api/admin/users/{uid}/unblock", headers=admin)
    assert client.get("/api/auth/me", headers=seeker).status_code == 200


def test_cannot_block_admin(client, db):
    admin = make_admin(db, client)
    me = client.get("/api/auth/me", headers=admin).json()
    assert client.post(f"/api/admin/users/{me['id']}/block", headers=admin, json={"reason": "test"}).status_code == 400


def test_directories_crud(client, db):
    seed_dirs(db)
    admin = make_admin(db, client)
    r = client.post("/api/admin/directories/cities", headers=admin, json={"name": "  Тараз  "})
    assert r.status_code == 201 and r.json()["name"] == "Тараз"
    cid = r.json()["id"]
    assert client.post("/api/admin/directories/cities", headers=admin, json={"name": "тараз"}).status_code == 409
    assert client.put(f"/api/admin/directories/cities/{cid}", headers=admin, json={"name": "Алматы"}).status_code == 409
    assert client.put(f"/api/admin/directories/cities/{cid}", headers=admin, json={"name": "Тараз (Жамбыл)"}).json()["name"] == "Тараз (Жамбыл)"
    assert client.delete(f"/api/admin/directories/cities/{cid}", headers=admin).status_code == 204
    assert client.post("/api/admin/directories/industries", headers=admin, json={"name": "Туризм"}).status_code == 201
    assert client.post("/api/admin/directories/skills", headers=make_user(client), json={"name": "X"}).status_code == 403


def test_delete_city_in_use(client, db):
    seed_dirs(db)
    admin = make_admin(db, client)
    seeker = make_user(client)
    rid = client.post("/api/my/resumes", headers=seeker, json=RESUME).json()["id"]
    assert client.delete("/api/admin/directories/cities/1", headers=admin).status_code == 204
    assert client.get(f"/api/resumes/{rid}", headers=seeker).json()["city"] is None


def test_stats(client, db):
    seed_dirs(db)
    admin = make_admin(db, client)
    make_user(client)
    emp = make_user(client, role="employer")
    fill_employer(client, emp)
    published_vacancy(client, emp, admin)
    s = client.get("/api/admin/stats", headers=admin).json()
    assert s["job_seekers"] == 1 and s["employers"] == 1 and s["vacancies_published"] == 1


def test_email_notifications(client, db):
    seed_dirs(db)
    admin = make_admin(db, client)
    emp = make_user(client, role="employer", email="hr@example.com")
    fill_employer(client, emp)
    seeker = make_user(client, email="cand@example.com")
    OUTBOX.clear()

    vid = published_vacancy(client, emp, admin)
    assert any(m["to"] == "hr@example.com" and "опубликована" in m["subject"] for m in OUTBOX)

    rid = client.post("/api/my/resumes", headers=seeker, json=RESUME).json()["id"]
    client.post(f"/api/my/resumes/{rid}/submit", headers=seeker)
    client.post(f"/api/admin/moderation/resumes/{rid}/reject", headers=admin, json={"reason": "Добавьте опыт"})
    assert any(m["to"] == "cand@example.com" and "Добавьте опыт" in m["body"] for m in OUTBOX)
    rid = published_resume(client, seeker, admin)

    resp = client.post("/api/responses", headers=seeker, json={"vacancy_id": vid, "resume_id": rid}).json()
    assert any(m["to"] == "hr@example.com" and "новый отклик" in m["subject"] for m in OUTBOX)

    client.post(f"/api/employer/responses/{resp['id']}/status", headers=emp, json={"status": "invited", "comment": "Ждём вас"})
    last = [m for m in OUTBOX if m["to"] == "cand@example.com"][-1]
    assert "Приглашение на собеседование" in last["body"] and "Ждём вас" in last["body"]


def test_unverified_cannot_login(client):
    register(client, email="u@example.com", verify=False)
    assert client.post("/api/auth/login", json={"login": "u@example.com", "password": "Secret123"}).status_code == 403
