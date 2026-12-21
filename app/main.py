import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app import config
from app.enums import LABELS
from app.files import ensure_media_dir
from app.routers import admin, directories, favorites, profiles, responses, resumes, search, vacancies
from app.routers import auth as auth_router
from app.security import auth

logging.basicConfig(format="%(asctime)s %(levelname)s [%(name)s] %(message)s")
logging.getLogger("jobcraft").setLevel(logging.INFO)

app = FastAPI(title="JobCraft", description="Веб-платформа поиска работы и подбора персонала", version="0.1.0")
auth.handle_errors(app)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    """Отдаём ошибки валидации в виде, удобном для фронтенда: detail — строка, errors — список."""
    messages = []
    for err in exc.errors():
        msg = str(err.get("msg", "Некорректное значение")).removeprefix("Value error, ")
        field = ".".join(str(p) for p in err.get("loc", []) if p not in ("body", "query", "path"))
        messages.append(f"{field}: {msg}" if field else msg)
    return JSONResponse(status_code=422, content={"detail": "; ".join(messages), "errors": messages})


# search подключается раньше resumes/vacancies, чтобы /api/resumes и /api/vacancies не путались с /{id}
for r in (auth_router, directories, profiles, search, resumes, vacancies, responses, favorites, admin):
    app.include_router(r.router)


@app.get("/api/enums", tags=["Справочники"], summary="Значения перечислений и их подписи")
def enums():
    return LABELS


@app.get("/api/health", tags=["Служебное"])
def health():
    return {"status": "ok"}


app.mount("/static", StaticFiles(directory=config.STATIC_DIR), name="static")
app.mount("/media", StaticFiles(directory=ensure_media_dir()), name="media")


def _page(name: str):
    return FileResponse(config.STATIC_DIR / name)


@app.get("/", include_in_schema=False)
def index_page():
    return _page("index.html")


# HTML-страницы: адрес -> файл в static/
PAGES = {
    "/dashboard": "dashboard.html",
    "/profile": "profile.html",
    "/my/resumes": "my-resumes.html",
    "/my/resumes/edit": "resume-edit.html",
    "/my/vacancies": "my-vacancies.html",
    "/my/vacancies/edit": "vacancy-edit.html",
    "/resume": "resume.html",
    "/vacancy": "vacancy.html",
    "/company": "company.html",
    "/vacancies": "vacancies.html",
    "/resumes": "resumes.html",
    "/my/responses": "my-responses.html",
    "/employer/responses": "employer-responses.html",
    "/favorites": "favorites.html",
    "/admin": "admin.html",
    "/admin/users": "admin-users.html",
    "/admin/directories": "admin-directories.html",
}


def _register_page(path: str, filename: str) -> None:
    app.add_api_route(path, lambda: _page(filename), include_in_schema=False, methods=["GET"])


for _path, _file in PAGES.items():
    _register_page(_path, _file)
