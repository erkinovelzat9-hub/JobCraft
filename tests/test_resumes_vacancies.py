from tests.conftest import RESUME, VACANCY, fill_employer, make_admin, make_user, publish, seed_dirs


def test_resume_lifecycle(client, db):
    seed_dirs(db)
    seeker = make_user(client)
    admin = make_admin(db, client)
    r = client.post("/api/my/resumes", headers=seeker, json=RESUME)
    assert r.status_code == 201, r.text
    resume = r.json()
    assert resume["status"] == "draft"
    assert resume["skills"] == ["FastAPI", "python"] or sorted(resume["skills"]) == ["FastAPI", "Python"]
    assert len(resume["experiences"]) == 1 and len(resume["educations"]) == 1
    rid = resume["id"]

    assert client.post(f"/api/my/resumes/{rid}/hide", headers=seeker).status_code == 409
    assert client.post(f"/api/my/resumes/{rid}/submit", headers=seeker).json()["status"] == "moderation"

    r = client.post(f"/api/admin/moderation/resumes/{rid}/reject", headers=admin, json={"reason": ""})
    assert r.status_code == 422  # причина обязательна
    r = client.post(f"/api/admin/moderation/resumes/{rid}/reject", headers=admin, json={"reason": "Нет опыта"})
    assert r.json()["status"] == "rejected"
    assert client.get(f"/api/resumes/{rid}", headers=seeker).json()["rejection_reason"] == "Нет опыта"

    client.post(f"/api/my/resumes/{rid}/submit", headers=seeker)
    publish(client, admin, "resumes", rid)
    assert client.post(f"/api/my/resumes/{rid}/hide", headers=seeker).json()["status"] == "hidden"
    assert client.post(f"/api/my/resumes/{rid}/show", headers=seeker).json()["status"] == "published"

    # Изменение опубликованного резюме отправляет его на повторную модерацию
    r = client.put(f"/api/my/resumes/{rid}", headers=seeker, json={**RESUME, "desired_salary": 600000})
    assert r.json()["status"] == "moderation"

    assert client.post(f"/api/my/resumes/{rid}/archive", headers=seeker).json()["status"] == "archived"
    assert client.put(f"/api/my/resumes/{rid}", headers=seeker, json=RESUME).status_code == 409
    assert client.post(f"/api/my/resumes/{rid}/restore", headers=seeker).json()["status"] == "draft"
    assert client.delete(f"/api/my/resumes/{rid}", headers=seeker).status_code == 204


def test_resume_validation(client, db):
    seed_dirs(db)
    seeker = make_user(client)
    bad = {**RESUME, "currency": None}
    assert client.post("/api/my/resumes", headers=seeker, json=bad).status_code == 422
    bad = {**RESUME, "experiences": [{"company": "A", "position": "B", "start_date": "2024-01-01", "end_date": "2023-01-01"}]}
    assert client.post("/api/my/resumes", headers=seeker, json=bad).status_code == 422
    bad = {**RESUME, "currency": "XXX"}
    assert client.post("/api/my/resumes", headers=seeker, json=bad).status_code == 422


def test_resume_access(client, db):
    seed_dirs(db)
    owner = make_user(client)
    other = make_user(client)
    employer = make_user(client, role="employer")
    admin = make_admin(db, client)
    rid = client.post("/api/my/resumes", headers=owner, json=RESUME).json()["id"]

    assert client.get(f"/api/resumes/{rid}", headers=other).status_code == 404
    assert client.put(f"/api/my/resumes/{rid}", headers=other, json=RESUME).status_code == 404
    assert client.delete(f"/api/my/resumes/{rid}", headers=other).status_code == 404
    assert client.get(f"/api/resumes/{rid}", headers=employer).status_code == 404  # черновик не виден
    assert client.post("/api/my/resumes", headers=employer, json=RESUME).status_code == 403

    client.post(f"/api/my/resumes/{rid}/submit", headers=owner)
    publish(client, admin, "resumes", rid)
    body = client.get(f"/api/resumes/{rid}", headers=employer).json()
    assert body["contacts"] is None  # по умолчанию контакты только после отклика
    assert body["contacts_hidden_reason"]


def test_contacts_visible_to_all_employers(client, db):
    seed_dirs(db)
    owner = make_user(client, email="cand@example.com")
    employer = make_user(client, role="employer")
    admin = make_admin(db, client)
    client.put("/api/profile/job-seeker", headers=owner, json={
        "last_name": "Петров", "first_name": "Пётр", "contacts_visibility": "all_employers"})
    rid = client.post("/api/my/resumes", headers=owner, json=RESUME).json()["id"]
    client.post(f"/api/my/resumes/{rid}/submit", headers=owner)
    publish(client, admin, "resumes", rid)
    assert client.get(f"/api/resumes/{rid}", headers=employer).json()["contacts"]["email"] == "cand@example.com"


def test_vacancy_lifecycle(client, db):
    seed_dirs(db)
    employer = make_user(client, role="employer")
    other = make_user(client, role="employer")
    admin = make_admin(db, client)

    assert client.post("/api/my/vacancies", headers=employer, json=VACANCY).status_code == 400  # нет профиля
    fill_employer(client, employer)
    r = client.post("/api/my/vacancies", headers=employer, json=VACANCY)
    assert r.status_code == 201, r.text
    vid = r.json()["id"]
    assert r.json()["status"] == "moderation"

    assert client.get(f"/api/vacancies/{vid}").status_code == 404  # гость не видит до публикации
    publish(client, admin, "vacancies", vid)
    body = client.get(f"/api/vacancies/{vid}").json()
    assert body["status"] == "published" and body["employer"]["company_name"] == "ООО Ромашка"

    assert client.put(f"/api/my/vacancies/{vid}", headers=other, json=VACANCY).status_code == 404
    assert client.delete(f"/api/my/vacancies/{vid}", headers=other).status_code == 404

    r = client.put(f"/api/my/vacancies/{vid}", headers=employer, json={**VACANCY, "title": "Senior"})
    assert r.json()["status"] == "moderation"
    assert client.post(f"/api/my/vacancies/{vid}/archive", headers=employer).json()["status"] == "archived"
    assert client.post(f"/api/my/vacancies/{vid}/restore", headers=employer).json()["status"] == "moderation"
    assert len(client.get("/api/my/vacancies", headers=employer).json()) == 1
    assert client.delete(f"/api/my/vacancies/{vid}", headers=employer).status_code == 204


def test_vacancy_salary_validation(client, db):
    seed_dirs(db)
    employer = make_user(client, role="employer")
    fill_employer(client, employer)
    r = client.post("/api/my/vacancies", headers=employer, json={**VACANCY, "salary_min": 900000})
    assert r.status_code == 422


def test_only_admin_moderates(client, db):
    seed_dirs(db)
    employer = make_user(client, role="employer")
    fill_employer(client, employer)
    vid = client.post("/api/my/vacancies", headers=employer, json=VACANCY).json()["id"]
    assert client.post(f"/api/admin/moderation/vacancies/{vid}/approve", headers=employer).status_code == 403


def test_directories(client, db):
    seed_dirs(db)
    assert [c["name"] for c in client.get("/api/directories/cities").json()] == ["Алматы", "Астана"]
    assert len(client.get("/api/directories/cities?q=аст").json()) == 1
    assert client.get("/api/directories/unknown").status_code == 422
