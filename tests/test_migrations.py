"""Миграции Alembic применяются с нуля, откатываются и совпадают с моделями.

Работает только на PostgreSQL (задайте TEST_DATABASE_URL).
"""
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app import config as app_config
from app.database import Base
from tests.conftest import TEST_DATABASE_URL, engine

pytestmark = pytest.mark.skipif(not TEST_DATABASE_URL.startswith("postgresql"), reason="нужен PostgreSQL")


def alembic_config() -> Config:
    cfg = Config(str(app_config.BASE_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(app_config.BASE_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", TEST_DATABASE_URL.replace("%", "%%"))
    return cfg


def test_upgrade_downgrade_and_models_match():
    Base.metadata.drop_all(engine)
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS alembic_version"))
    cfg = alembic_config()
    command.upgrade(cfg, "head")
    command.check(cfg)  # падает, если модели расходятся с миграциями
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS alembic_version"))
