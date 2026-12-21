"""Служебные команды.

    python -m app.cli migrate                      — применить миграции Alembic
    python -m app.cli seed                         — заполнить справочники начальными значениями
    python -m app.cli create-admin EMAIL PASSWORD  — создать администратора
"""
import argparse
import sys
from pathlib import Path

from sqlalchemy import select

from app import config
from app.database import SessionLocal


def migrate() -> None:
    from alembic import command
    from alembic.config import Config

    cfg = Config(str(config.BASE_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(config.BASE_DIR / "alembic"))
    command.upgrade(cfg, "head")


def seed() -> None:
    from app.models import City, Industry, Skill
    from app.seed_data import CITIES, INDUSTRIES, SKILLS

    with SessionLocal() as db:
        added = 0
        for model, names in ((City, CITIES), (Industry, INDUSTRIES), (Skill, SKILLS)):
            existing = set(db.scalars(select(model.name)))
            for name in names:
                if name not in existing:
                    db.add(model(name=name))
                    added += 1
        db.commit()
    print(f"Справочники заполнены, добавлено записей: {added}")


def create_admin(email: str, password: str) -> None:
    from app.enums import Role
    from app.models import User
    from app.routers.auth import create_user
    from app.security import password_problems

    problems = password_problems(password)
    if problems:
        sys.exit("Пароль должен быть: " + ", ".join(problems))
    email = email.strip().lower()
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.email == email)):
            sys.exit(f"Пользователь {email} уже существует")
        create_user(db, email=email, phone=None, password=password, role=Role.ADMIN, is_verified=True)
        db.commit()
    print(f"Администратор {email} создан")


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("migrate")
    sub.add_parser("seed")
    p = sub.add_parser("create-admin")
    p.add_argument("email")
    p.add_argument("password")
    args = parser.parse_args(argv)

    if args.cmd == "migrate":
        migrate()
    elif args.cmd == "seed":
        seed()
    elif args.cmd == "create-admin":
        create_admin(args.email, args.password)


if __name__ == "__main__":
    main()
