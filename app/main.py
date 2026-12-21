from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app import config
from app.enums import LABELS
from app.routers import auth as auth_router
from app.security import auth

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


app.include_router(auth_router.router)


@app.get("/api/enums", tags=["Справочники"], summary="Значения перечислений и их подписи")
def enums():
    return LABELS


@app.get("/api/health", tags=["Служебное"])
def health():
    return {"status": "ok"}


app.mount("/static", StaticFiles(directory=config.STATIC_DIR), name="static")


def _page(name: str):
    return FileResponse(config.STATIC_DIR / name)


@app.get("/", include_in_schema=False)
def index_page():
    return _page("index.html")


@app.get("/dashboard", include_in_schema=False)
def dashboard_page():
    return _page("dashboard.html")
