import io

from tests.conftest import fill_employer, make_user, seed_dirs

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100


def test_seeker_profile(client, db):
    seed_dirs(db)
    h = make_user(client)
    r = client.put("/api/profile/job-seeker", headers=h, json={
        "last_name": "Иванов", "first_name": "Иван", "city_id": 1,
        "contact_phone": "+7 701 000 00 00", "contacts_visibility": "all_employers",
    })
    assert r.status_code == 200, r.text
    body = client.get("/api/profile", headers=h).json()["job_seeker"]
    assert body["last_name"] == "Иванов" and body["city"]["name"] == "Алматы"
    assert body["contact_phone"] == "+77010000000"


def test_profile_unknown_city(client, db):
    h = make_user(client)
    r = client.put("/api/profile/job-seeker", headers=h, json={"last_name": "A", "first_name": "B", "city_id": 999})
    assert r.status_code == 422


def test_employer_cannot_edit_seeker_profile(client):
    h = make_user(client, role="employer")
    r = client.put("/api/profile/job-seeker", headers=h, json={"last_name": "A", "first_name": "B"})
    assert r.status_code == 403


def test_employer_profile_and_logo(client, db):
    seed_dirs(db)
    h = make_user(client, role="employer")
    body = fill_employer(client, h)
    assert body["website"].startswith("https://romashka.kz")
    r = client.post("/api/profile/employer/logo", headers=h, files={"file": ("logo.png", io.BytesIO(PNG), "image/png")})
    assert r.status_code == 200, r.text
    url = r.json()["logo_url"]
    assert url.startswith("/media/logos/") and url.endswith(".png")
    assert client.get(url).status_code == 200
    company = client.get(f"/api/companies/{body['id']}").json()
    assert company["company"]["logo_url"] == url


def test_upload_rejects_non_image(client):
    h = make_user(client)
    r = client.post("/api/profile/job-seeker/photo", headers=h,
                    files={"file": ("evil.png", io.BytesIO(b"<script>alert(1)</script>"), "image/png")})
    assert r.status_code == 415


def test_upload_too_large(client):
    h = make_user(client)
    big = b"\xff\xd8\xff" + b"0" * (6 * 1024 * 1024)
    r = client.post("/api/profile/job-seeker/photo", headers=h, files={"file": ("a.jpg", io.BytesIO(big), "image/jpeg")})
    assert r.status_code == 413
