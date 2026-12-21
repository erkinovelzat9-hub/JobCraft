from tests.conftest import fill_employer, make_admin, make_user, published_resume, published_vacancy, seed_dirs


def setup(client, db):
    seed_dirs(db)
    admin = make_admin(db, client)
    emp = make_user(client, role="employer")
    fill_employer(client, emp)
    seeker = make_user(client, email="cand@example.com")
    vid = published_vacancy(client, emp, admin)
    rid = published_resume(client, seeker, admin)
    return admin, emp, seeker, vid, rid


def test_response_flow(client, db):
    admin, emp, seeker, vid, rid = setup(client, db)
    r = client.post("/api/responses", headers=seeker, json={"vacancy_id": vid, "resume_id": rid, "cover_letter": "Хочу к вам"})
    assert r.status_code == 201, r.text
    resp_id = r.json()["id"]
    assert r.json()["status"] == "sent" and r.json()["can_withdraw"]

    # Повторный отклик запрещён
    assert client.post("/api/responses", headers=seeker, json={"vacancy_id": vid, "resume_id": rid}).status_code == 409

    # Работодатель видит отклик и контакты кандидата (настройка по умолчанию — после отклика)
    lst = client.get("/api/employer/responses", headers=emp).json()
    assert [x["id"] for x in lst] == [resp_id]
    assert client.get(f"/api/resumes/{rid}", headers=emp).json()["contacts"]["email"] == "cand@example.com"

    r = client.post(f"/api/employer/responses/{resp_id}/status", headers=emp, json={"status": "viewed"})
    assert r.json()["status"] == "viewed"
    r = client.post(f"/api/employer/responses/{resp_id}/status", headers=emp,
                    json={"status": "invited", "comment": "Ждём в понедельник в 10:00"})
    assert r.json()["status"] == "invited"

    mine = client.get("/api/my/responses", headers=seeker).json()
    assert mine[0]["status"] == "invited" and mine[0]["employer_comment"].startswith("Ждём")
    assert mine[0]["can_withdraw"] is False
    # После решения работодателя отозвать нельзя
    assert client.post(f"/api/my/responses/{resp_id}/withdraw", headers=seeker).status_code == 409


def test_withdraw_and_respond_again(client, db):
    admin, emp, seeker, vid, rid = setup(client, db)
    resp_id = client.post("/api/responses", headers=seeker, json={"vacancy_id": vid, "resume_id": rid}).json()["id"]
    r = client.post(f"/api/my/responses/{resp_id}/withdraw", headers=seeker)
    assert r.json()["status"] == "withdrawn"
    assert client.get("/api/employer/responses", headers=emp).json() == []
    assert client.post(f"/api/employer/responses/{resp_id}/status", headers=emp, json={"status": "invited"}).status_code == 409
    # Контакты снова скрыты, т.к. отклик отозван
    assert client.get(f"/api/resumes/{rid}", headers=emp).json()["contacts"] is None
    r = client.post("/api/responses", headers=seeker, json={"vacancy_id": vid, "resume_id": rid})
    assert r.status_code == 201 and r.json()["id"] == resp_id and r.json()["status"] == "sent"


def test_response_permissions(client, db):
    admin, emp, seeker, vid, rid = setup(client, db)
    other_seeker = make_user(client)
    other_emp = make_user(client, role="employer")
    assert client.post("/api/responses", headers=other_seeker, json={"vacancy_id": vid, "resume_id": rid}).status_code == 404
    assert client.post("/api/responses", headers=emp, json={"vacancy_id": vid, "resume_id": rid}).status_code == 403
    resp_id = client.post("/api/responses", headers=seeker, json={"vacancy_id": vid, "resume_id": rid}).json()["id"]
    assert client.post(f"/api/employer/responses/{resp_id}/status", headers=other_emp, json={"status": "invited"}).status_code == 404
    assert client.post(f"/api/my/responses/{resp_id}/withdraw", headers=other_seeker).status_code == 404
    assert client.get("/api/employer/responses", headers=other_emp).json() == []
    assert client.post(f"/api/employer/responses/{resp_id}/status", headers=emp, json={"status": "withdrawn"}).status_code == 422


def test_cannot_respond_with_draft_or_to_unpublished(client, db):
    admin, emp, seeker, vid, rid = setup(client, db)
    from tests.conftest import RESUME, VACANCY

    draft = client.post("/api/my/resumes", headers=seeker, json=RESUME).json()["id"]
    assert client.post("/api/responses", headers=seeker, json={"vacancy_id": vid, "resume_id": draft}).status_code == 409
    pending = client.post("/api/my/vacancies", headers=emp, json=VACANCY).json()["id"]
    assert client.post("/api/responses", headers=seeker, json={"vacancy_id": pending, "resume_id": rid}).status_code == 409


def test_seeker_sees_vacancy_after_archive(client, db):
    admin, emp, seeker, vid, rid = setup(client, db)
    client.post("/api/responses", headers=seeker, json={"vacancy_id": vid, "resume_id": rid})
    client.post(f"/api/my/vacancies/{vid}/archive", headers=emp)
    body = client.get(f"/api/vacancies/{vid}", headers=seeker).json()
    assert body["status"] == "archived" and body["my_response_status"] == "sent"


def test_favorites(client, db):
    admin, emp, seeker, vid, rid = setup(client, db)
    assert client.post(f"/api/favorites/vacancies/{vid}", headers=seeker).status_code == 201
    assert client.post(f"/api/favorites/vacancies/{vid}", headers=seeker).status_code == 201  # идемпотентно
    assert [v["id"] for v in client.get("/api/favorites/vacancies", headers=seeker).json()] == [vid]
    assert client.get("/api/vacancies", headers=seeker).json()["items"][0]["is_favorite"] is True
    client.delete(f"/api/favorites/vacancies/{vid}", headers=seeker)
    assert client.get("/api/favorites/vacancies", headers=seeker).json() == []

    assert client.post(f"/api/favorites/resumes/{rid}", headers=emp).status_code == 201
    assert client.get(f"/api/resumes/{rid}", headers=emp).json()["is_favorite"] is True
    assert [r["id"] for r in client.get("/api/favorites/resumes", headers=emp).json()] == [rid]
    assert client.post(f"/api/favorites/resumes/{rid}", headers=seeker).status_code == 403
    assert client.post("/api/favorites/resumes/9999", headers=emp).status_code == 404
