# JobCraft

Веб-платформа поиска работы и подбора персонала: соискатели публикуют резюме и откликаются на вакансии,
работодатели публикуют вакансии и работают с откликами, модераторы проверяют контент и ведут справочники.

**Стек:** Python 3.13, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL 16, HTML/CSS/JavaScript (Bootstrap 5),
nginx, Docker.

## Возможности

- Регистрация по e-mail или телефону с подтверждением кодом или ссылкой, вход по паролю или по коду из SMS,
  восстановление пароля. Роли: соискатель, работодатель, администратор.
- Профили соискателя (с фото и настройкой видимости контактов) и компании (с логотипом и публичной страницей).
- Конструктор резюме: опыт, образование, навыки; статусы черновик → модерация → опубликовано / отклонено,
  скрыто, архив.
- Вакансии с модерацией, поиск вакансий и резюме с фильтрами (город, вилка зарплаты, график, занятость,
  опыт, отрасль, навыки) и сортировкой по дате и зарплате.
- Отклики со статусами, отзыв отклика, приглашения и отказы с сообщением кандидату, избранное.
- E-mail уведомления о новых откликах, смене статуса и результатах модерации.
- Панель администратора: модерация с обязательной причиной отказа, блокировка пользователей, справочники.
- HTTPS через nginx, ежедневные резервные копии с хранением 14 дней и проверкой восстановления.

## Быстрый старт (разработка)

```bash
cp .env.example .env              # задайте POSTGRES_PASSWORD и JWT_SECRET_KEY
docker compose up --build
docker compose exec api python -m app.cli create-admin admin@example.com 'Admin12345'
```

- Сайт: http://localhost:8000
- Документация API (Swagger): http://localhost:8000/docs
- Коды подтверждения и письма без настроенного SMTP пишутся в журнал: `docker compose logs -f api`

Боевой запуск с HTTPS и резервным копированием:

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

Подробно — в [руководстве администратора](docs/admin-guide.md).

## Без Docker

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
# нужен PostgreSQL; параметры подключения — в .env (POSTGRES_*)
python -m app.init_db                 # миграции Alembic + справочники
uvicorn app.main:app --reload
```

## Тесты

```bash
pytest                                                        # SQLite в памяти
TEST_DATABASE_URL=postgresql+psycopg2://user:pass@localhost:5433/jobcraft_test pytest   # PostgreSQL + проверка миграций
```

Тесты запускаются в GitHub Actions (`.github/workflows/tests.yml`) на SQLite и PostgreSQL.

После изменения моделей создайте миграцию: `alembic revision --autogenerate -m "описание"`.

## Документация

| Документ | Содержание |
|---|---|
| [docs/tz.md](docs/tz.md) | Техническое задание (ГОСТ 19.201-78) |
| [docs/architecture.md](docs/architecture.md) | Архитектура, безопасность, описание БД, соответствие ТЗ |
| [docs/admin-guide.md](docs/admin-guide.md) | Развёртывание, HTTPS, почта и SMS, резервное копирование, обслуживание |
| [docs/user-guide.md](docs/user-guide.md) | Руководство соискателя и работодателя |

## Структура

```
app/            backend: роутеры, схемы, сервисы, модели
alembic/        миграции БД
static/         страницы и скрипты интерфейса
deploy/         nginx, сертификаты, резервное копирование
docs/           документация
tests/          автотесты
```
