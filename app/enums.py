"""Перечисления предметной области JobCraft.

Значения хранятся в БД как строки, подписи используются в интерфейсе.
"""
from enum import StrEnum


class Role(StrEnum):
    JOB_SEEKER = "job_seeker"
    EMPLOYER = "employer"
    ADMIN = "admin"


class ResumeStatus(StrEnum):
    DRAFT = "draft"              # Черновик
    MODERATION = "moderation"    # На модерации
    PUBLISHED = "published"      # Опубликовано
    REJECTED = "rejected"        # Отклонено
    HIDDEN = "hidden"            # Скрыто
    ARCHIVED = "archived"        # В архиве


class VacancyStatus(StrEnum):
    MODERATION = "moderation"    # На модерации
    PUBLISHED = "published"      # Опубликована
    REJECTED = "rejected"        # Отклонена
    ARCHIVED = "archived"        # В архиве


class ResponseStatus(StrEnum):
    SENT = "sent"                # Отправлен
    VIEWED = "viewed"            # Просмотрен
    INVITED = "invited"          # Приглашение на собеседование
    REJECTED = "rejected"        # Отклонён
    WITHDRAWN = "withdrawn"      # Отозван


class Schedule(StrEnum):
    FULL_DAY = "full_day"        # Полный день
    SHIFT = "shift"              # Сменный график
    FLEXIBLE = "flexible"        # Гибкий график
    REMOTE = "remote"            # Удалённая работа
    ROTATION = "rotation"        # Вахтовый метод


class EmploymentType(StrEnum):
    FULL = "full"                # Полная занятость
    PART = "part"                # Частичная занятость
    PROJECT = "project"          # Проектная работа
    INTERNSHIP = "internship"    # Стажировка
    VOLUNTEER = "volunteer"      # Волонтёрство


class Experience(StrEnum):
    NONE = "none"                # Нет опыта
    FROM_1_TO_3 = "1_3"          # От 1 до 3 лет
    FROM_3_TO_6 = "3_6"          # От 3 до 6 лет
    MORE_THAN_6 = "6_plus"       # Более 6 лет


class Currency(StrEnum):
    KZT = "KZT"
    RUB = "RUB"
    UZS = "UZS"
    KGS = "KGS"
    USD = "USD"
    EUR = "EUR"


class CodePurpose(StrEnum):
    VERIFY = "verify"                # подтверждение e-mail / телефона при регистрации
    RESET_PASSWORD = "reset_password"
    LOGIN = "login"                  # вход по одноразовому коду


class ContactsVisibility(StrEnum):
    ALL_EMPLOYERS = "all_employers"  # Видны всем работодателям
    ON_RESPONSE = "on_response"      # Только работодателям, на чьи вакансии был отклик
    HIDDEN = "hidden"                # Скрыты


LABELS: dict[str, dict[str, str]] = {
    "role": {"job_seeker": "Соискатель", "employer": "Работодатель", "admin": "Администратор"},
    "resume_status": {
        "draft": "Черновик", "moderation": "На модерации", "published": "Опубликовано",
        "rejected": "Отклонено", "hidden": "Скрыто", "archived": "В архиве",
    },
    "vacancy_status": {
        "moderation": "На модерации", "published": "Опубликована",
        "rejected": "Отклонена", "archived": "В архиве",
    },
    "response_status": {
        "sent": "Отправлен", "viewed": "Просмотрен", "invited": "Приглашение на собеседование",
        "rejected": "Отклонён", "withdrawn": "Отозван",
    },
    "schedule": {
        "full_day": "Полный день", "shift": "Сменный график", "flexible": "Гибкий график",
        "remote": "Удалённая работа", "rotation": "Вахтовый метод",
    },
    "employment_type": {
        "full": "Полная занятость", "part": "Частичная занятость", "project": "Проектная работа",
        "internship": "Стажировка", "volunteer": "Волонтёрство",
    },
    "experience": {
        "none": "Нет опыта", "1_3": "От 1 до 3 лет", "3_6": "От 3 до 6 лет", "6_plus": "Более 6 лет",
    },
    "currency": {c.value: c.value for c in Currency},
    "contacts_visibility": {
        "all_employers": "Видны всем работодателям",
        "on_response": "Только работодателям, которым я откликнулся",
        "hidden": "Скрыты",
    },
}


def values(enum_cls) -> list[str]:
    return [item.value for item in enum_cls]
