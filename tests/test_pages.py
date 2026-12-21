"""Все HTML-страницы отдаются, а служебные адреса работают."""
import io
import os

import pytest

from app.main import PAGES
from tests.conftest import make_user


@pytest.mark.parametrize("path", ["/", *PAGES])
def test_pages_served(client, path):
    r = client.get(path)
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    assert "/static/js/app.js" in r.text


def test_health_and_openapi(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/openapi.json").status_code == 200


def test_enums(client):
    e = client.get("/api/enums").json()
    assert e["response_status"]["invited"] == "Приглашение на собеседование"
    assert set(e["resume_status"]) == {"draft", "moderation", "published", "rejected", "hidden", "archived"}


def test_photo_replace_removes_old_file(client):
    from app import config

    h = make_user(client)
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
    first = client.post("/api/profile/job-seeker/photo", headers=h, files={"file": ("a.png", io.BytesIO(png), "image/png")}).json()
    second = client.post("/api/profile/job-seeker/photo", headers=h, files={"file": ("b.png", io.BytesIO(png), "image/png")}).json()
    old = config.MEDIA_DIR / first["photo_url"].removeprefix("/media/")
    new = config.MEDIA_DIR / second["photo_url"].removeprefix("/media/")
    assert not old.exists() and new.exists()
    client.delete("/api/profile/job-seeker/photo", headers=h)
    assert not os.path.exists(new)
