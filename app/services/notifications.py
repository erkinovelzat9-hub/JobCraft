"""Уведомления пользователей о событиях платформы.

Функции вызываются в фоне (BackgroundTasks) и сами открывают сессию БД.
На этой стадии уведомления только пишутся в журнал; отправка e-mail
подключается на стадии 4.
"""
import logging

from app.database import SessionLocal
from app.models import Response

log = logging.getLogger("jobcraft.notifications")

# Тесты подменяют фабрику сессий на тестовую БД
session_factory = SessionLocal


def new_response(response_id: int) -> None:
    with session_factory() as db:
        response = db.get(Response, response_id)
        if response:
            log.info("Новый отклик #%s на вакансию «%s»", response.id, response.vacancy.title)


def response_status_changed(response_id: int) -> None:
    with session_factory() as db:
        response = db.get(Response, response_id)
        if response:
            log.info("Отклик #%s: новый статус %s", response.id, response.status)
