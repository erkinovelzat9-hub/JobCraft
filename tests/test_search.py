from tests.conftest import VACANCY, fill_employer, make_admin, make_user, published_resume, published_vacancy, seed_dirs


def setup(client, db):
    seed_dirs(db)
    admin = make_admin(db, client)
    emp = make_user(client, role="employer")
    fill_employer(client, emp, "Kaspi")
    v1 = published_vacancy(client, emp, admin, title="Python-разработчик", salary_min=300000, salary_max=500000,
                           skills=["Python", "Django"], schedule="remote")
    v2 = published_vacancy(client, emp, admin, title="Бухгалтер", city_id=2, salary_min=200000, salary_max=None,
                           skills=["1С"], schedule="full_day", description="Ведение учёта 100% белая зарплата")
    v3 = published_vacancy(client, emp, admin, title="Data Engineer", salary_min=None, salary_max=900000,
                           skills=["Python", "SQL"], required_experience="3_6", schedule="flexible")
    # Вакансия на модерации не должна находиться
    client.post("/api/my/vacancies", headers=emp, json={**VACANCY, "title": "Скрытая Python"})
    return admin, emp, (v1, v2, v3)


def ids(resp):
    assert resp.status_code == 200, resp.text
    return [i["id"] for i in resp.json()["items"]]


def test_vacancy_search_filters(client, db):
    _, _, (v1, v2, v3) = setup(client, db)
    assert set(ids(client.get("/api/vacancies"))) == {v1, v2, v3}
    assert set(ids(client.get("/api/vacancies?q=python"))) == {v1, v3}
    assert ids(client.get("/api/vacancies?q=kaspi&city_id=2")) == [v2]
    assert set(ids(client.get("/api/vacancies?skills=python"))) == {v1, v3}
    assert ids(client.get("/api/vacancies?skills=python&skills=sql")) == [v3]
    assert ids(client.get("/api/vacancies?schedule=full_day")) == [v2]
    assert set(ids(client.get("/api/vacancies?schedule=full_day&schedule=remote"))) == {v1, v2}
    assert ids(client.get("/api/vacancies?experience=3_6")) == [v3]
    assert set(ids(client.get("/api/vacancies?salary_from=450000"))) == {v1, v3}
    assert set(ids(client.get("/api/vacancies?salary_to=250000"))) == {v2}
    assert ids(client.get("/api/vacancies?q=100%")) == [v2]  # % не работает как шаблон
    assert client.get("/api/vacancies?schedule=bad").status_code == 422


def test_vacancy_sort_and_pagination(client, db):
    _, _, (v1, v2, v3) = setup(client, db)
    assert ids(client.get("/api/vacancies?sort=salary_desc")) == [v3, v1, v2]
    assert ids(client.get("/api/vacancies?sort=salary_asc")) == [v2, v1, v3]
    assert ids(client.get("/api/vacancies?sort=date")) == [v3, v2, v1]
    page = client.get("/api/vacancies?per_page=2&page=2").json()
    assert page["total"] == 3 and page["pages"] == 2 and len(page["items"]) == 1


def test_blocked_employer_vacancies_hidden(client, db):
    from app.models import User

    _, emp, _ = setup(client, db)
    me = client.get("/api/auth/me", headers=emp).json()
    db.get(User, me["id"]).is_blocked = True
    db.commit()
    assert client.get("/api/vacancies").json()["total"] == 0


def test_resume_search(client, db):
    seed_dirs(db)
    admin = make_admin(db, client)
    s1, s2 = make_user(client), make_user(client)
    emp = make_user(client, role="employer")
    r1 = published_resume(client, s1, admin, desired_position="Python developer", desired_salary=400000, skills=["Python"])
    r2 = published_resume(client, s2, admin, desired_position="Менеджер по продажам", desired_salary=250000,
                          skills=["Продажи"], city_id=2, experience_level="6_plus")
    assert client.get("/api/resumes", headers=s1).status_code == 403  # соискатели не ищут резюме
    assert client.get("/api/resumes").status_code == 401
    assert set(ids(client.get("/api/resumes", headers=emp))) == {r1, r2}
    assert ids(client.get("/api/resumes?q=продаж", headers=emp)) == [r2]
    assert ids(client.get("/api/resumes?city_id=2", headers=emp)) == [r2]
    assert ids(client.get("/api/resumes?experience=6_plus", headers=emp)) == [r2]
    assert ids(client.get("/api/resumes?salary_from=300000", headers=emp)) == [r1]
    assert ids(client.get("/api/resumes?sort=salary_asc", headers=emp)) == [r2, r1]
    client.post(f"/api/my/resumes/{r1}/hide", headers=s1)
    assert ids(client.get("/api/resumes", headers=emp)) == [r2]
