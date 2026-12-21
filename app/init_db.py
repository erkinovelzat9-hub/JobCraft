"""Подготовка БД при старте контейнера: миграции Alembic + справочники."""
from app.cli import migrate, seed


def init_db() -> None:
    print("Применяем миграции Alembic...")
    migrate()
    seed()
    print("База данных готова.")


if __name__ == "__main__":
    init_db()
