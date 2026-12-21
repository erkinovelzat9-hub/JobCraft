# JobCraft

Веб-платформа поиска работы и подбора персонала (FastAPI + PostgreSQL + HTML/CSS/JS).

## Быстрый старт (Docker)

```bash
cp .env.example .env        # задайте POSTGRES_PASSWORD и JWT_SECRET_KEY
docker compose up --build
docker compose exec api python -m app.cli create-admin admin@example.com 'Admin12345'
```

Сайт: http://localhost:8000, документация API: http://localhost:8000/docs.

При старте контейнер применяет миграции Alembic (`python -m app.init_db`) и заполняет справочники.

> Если БД создавалась старой версией проекта (через `create_all`), удалите том:
> `docker compose down -v`, иначе первая миграция упадёт на уже существующих таблицах.

## Локальная разработка

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
python -m app.init_db            # миграции + справочники
uvicorn app.main:app --reload
pytest                           # тесты (SQLite в памяти; TEST_DATABASE_URL — для PostgreSQL)
```

Новая миграция после изменения моделей: `alembic revision --autogenerate -m "описание"`.
