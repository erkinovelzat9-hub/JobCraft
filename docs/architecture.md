# Архитектура и база данных JobCraft

## Общая схема

```mermaid
flowchart LR
    B[Браузер<br/>HTML + CSS + JS] -- HTTPS --> N[nginx<br/>TLS, статика, /media]
    N -- HTTP --> A[FastAPI + Uvicorn<br/>REST API и HTML-страницы]
    A -- SQLAlchemy --> P[(PostgreSQL 16)]
    A -- файлы --> M[(Том media<br/>фото и логотипы)]
    A -- SMTP --> E[Почтовый сервер]
    A -- HTTP --> S[SMS-шлюз]
    K[backup<br/>cron + pg_dump] --> P
    K --> M
    K --> D[(Каталог backups<br/>на сервере)]
```

| Компонент | Технология | Назначение |
|---|---|---|
| Frontend | HTML, CSS, JavaScript, Bootstrap 5 (в репозитории, без CDN) | Адаптивные страницы для Desktop, Tablet, Mobile |
| Backend | Python 3.13, FastAPI, Uvicorn | REST API `/api/...`, отдача страниц, загрузка файлов |
| ORM и миграции | SQLAlchemy 2, Alembic | Модели и версионирование схемы |
| СУБД | PostgreSQL 16 | Хранение данных, ограничения целостности, транзакции |
| Авторизация | AuthX (JWT), bcrypt | Токен в cookie (HttpOnly, Secure, SameSite=Lax) + CSRF-токен, либо заголовок `Authorization: Bearer` |
| Прокси | nginx | HTTPS (TLS 1.2/1.3), редирект с HTTP, HSTS, статика и `/media` |
| Резервное копирование | postgres:16-alpine + cron | Ежедневный `pg_dump`, архив файлов, хранение 14 дней |
| Контейнеризация | Docker, Docker Compose | `docker-compose.yml` — разработка, `docker-compose.prod.yml` — боевой запуск |

## Структура кода

```
app/
  main.py            приложение FastAPI, подключение роутеров, HTML-страницы
  config.py          настройки из переменных окружения
  database.py        подключение к БД, сессии
  models.py          ORM-модели (таблицы)
  enums.py           роли, статусы, справочные перечисления и их подписи
  security.py        пароли (bcrypt), JWT, проверка ролей
  files.py           сохранение изображений (проверка формата по содержимому)
  cli.py             команды: migrate, seed, create-admin
  routers/           auth, profiles, resumes, vacancies, search, responses, favorites, directories, admin
  schemas/           Pydantic-схемы запросов и ответов с валидацией
  services/          access (права доступа), search (фильтры), codes (одноразовые коды),
                     notifications (уведомления), messaging (e-mail и SMS)
alembic/versions/    миграции схемы БД
static/              страницы, js/app.js (общие функции), js/search.js (поиск), css, vendor/bootstrap
deploy/              nginx, сертификаты, скрипты резервного копирования
tests/               автотесты pytest
```

## Безопасность

- **HTTPS.** nginx принимает только HTTPS, HTTP перенаправляется; HSTS, `X-Frame-Options: DENY`, `nosniff`.
- **Пароли** хранятся как bcrypt-хеш. Правила: от 8 символов, буква и цифра, не более 72 байт (ограничение bcrypt).
- **Одноразовые коды** (подтверждение, вход, сброс пароля) хранятся как HMAC-SHA256, действуют 15 минут,
  не более 5 попыток, повторная отправка не чаще раза в минуту. Ответ на запрос кода не раскрывает,
  есть ли такой пользователь.
- **Ролевое разграничение.** Роль выбирается при регистрации только из «Соискатель» и «Работодатель»;
  администратор создаётся командой `python -m app.cli create-admin`. Каждый эндпоинт проверяет роль
  (`require_job_seeker`, `require_employer`, `require_admin`), а изменение данных — владельца.
  Чужие объекты отвечают 404, чтобы не раскрывать их существование.
- **Блокировка** действует сразу: заблокированный пользователь не может войти, а уже выданный токен отклоняется.
- **CSRF.** При работе через cookie изменяющие запросы требуют заголовок `X-CSRF-TOKEN`.
- **Загрузка файлов**: только JPEG, PNG, WebP (проверка сигнатуры файла), до 5 МБ, случайные имена.
- **XSS**: весь пользовательский текст на страницах экранируется (`JC.esc`).
- **Целостность данных**: внешние ключи, уникальные ключи и CHECK-ограничения на роли, статусы, валюты,
  вилку зарплаты; изменения выполняются в транзакциях PostgreSQL.

## База данных

### ER-диаграмма

```mermaid
erDiagram
    users ||--o| job_seekers : "профиль"
    users ||--o| employers : "профиль"
    users ||--o{ one_time_codes : "коды"
    job_seekers ||--o{ resumes : "резюме"
    employers ||--o{ vacancies : "вакансии"
    resumes ||--o{ resume_experiences : "опыт"
    resumes ||--o{ resume_educations : "образование"
    resumes }o--o{ skills : "resume_skills"
    vacancies }o--o{ skills : "vacancy_skills"
    vacancies ||--o{ responses : "отклики"
    resumes ||--o{ responses : "отклики"
    employers ||--o{ favorite_resumes : "избранное"
    resumes ||--o{ favorite_resumes : ""
    job_seekers ||--o{ favorite_vacancies : "избранное"
    vacancies ||--o{ favorite_vacancies : ""
    cities ||--o{ resumes : ""
    cities ||--o{ vacancies : ""
    industries ||--o{ vacancies : ""
    industries ||--o{ employers : ""
```

### Таблицы

| Таблица | Назначение | Ключевые поля |
|---|---|---|
| `users` | Учётные записи | `email`, `phone` (уникальные, нужен хотя бы один), `password_hash`, `role` (`job_seeker`, `employer`, `admin`), `is_verified`, `is_blocked`, `blocked_reason` |
| `job_seekers` | Профиль соискателя | ФИО, `birth_date`, `city_id`, `photo_url`, `contact_email`, `contact_phone`, `contacts_visibility` |
| `employers` | Профиль компании | `company_name`, `description`, `logo_url`, `website`, `city_id`, `industry_id` |
| `resumes` | Резюме | `desired_position`, `desired_salary`, `currency`, `city_id`, `industry_id`, `schedule`, `employment_type`, `experience_level`, `about`, `status`, `rejection_reason`, `published_at` |
| `resume_experiences` | Места работы | `company`, `position`, `start_date`, `end_date` (пусто — по настоящее время), `description` |
| `resume_educations` | Образование | `institution`, `specialty`, `degree`, `graduation_year` |
| `vacancies` | Вакансии | `title`, `city_id`, `industry_id`, `salary_min`, `salary_max`, `currency`, `schedule`, `employment_type`, `required_experience`, `description`, `status`, `rejection_reason`, `published_at` |
| `skills`, `resume_skills`, `vacancy_skills` | Ключевые навыки и связи «многие ко многим» | |
| `cities`, `industries` | Справочники городов и отраслей | `name` (уникальное) |
| `responses` | Отклики | `vacancy_id`, `resume_id` (пара уникальна), `cover_letter`, `status`, `employer_comment` |
| `favorite_resumes` | Избранные резюме работодателя | `employer_id`, `resume_id` |
| `favorite_vacancies` | Избранные вакансии соискателя | `job_seeker_id`, `vacancy_id` |
| `one_time_codes` | Одноразовые коды | `user_id`, `purpose` (`verify`, `reset_password`, `login`), `code_hash`, `attempts`, `expires_at`, `used_at` |
| `alembic_version` | Версия схемы (служебная) | |

Удаление пользователя каскадно удаляет его профиль, резюме, вакансии, отклики и избранное.
Удаление значения справочника очищает ссылку на него (`ON DELETE SET NULL`).

### Перечисления

| Поле | Значения |
|---|---|
| Статус резюме | `draft` Черновик, `moderation` На модерации, `published` Опубликовано, `rejected` Отклонено, `hidden` Скрыто, `archived` В архиве |
| Статус вакансии | `moderation` На модерации, `published` Опубликована, `rejected` Отклонена, `archived` В архиве |
| Статус отклика | `sent` Отправлен, `viewed` Просмотрен, `invited` Приглашение на собеседование, `rejected` Отклонён, `withdrawn` Отозван |
| График | полный день, сменный, гибкий, удалённая работа, вахта |
| Тип занятости | полная, частичная, проектная, стажировка, волонтёрство |
| Опыт | нет опыта, 1–3 года, 3–6 лет, более 6 лет |
| Валюта | KZT, RUB, UZS, KGS, USD, EUR |
| Видимость контактов | всем работодателям; только тем, кому кандидат откликнулся; скрыты |

### Жизненный цикл резюме

```mermaid
stateDiagram-v2
    [*] --> draft: создание
    draft --> moderation: отправить на модерацию
    rejected --> moderation: исправить и отправить
    moderation --> published: модератор одобрил
    moderation --> rejected: модератор отклонил (с причиной)
    published --> hidden: скрыть
    hidden --> published: показать
    published --> moderation: изменение
    hidden --> moderation: изменение
    draft --> archived
    moderation --> archived
    published --> archived
    rejected --> archived
    hidden --> archived
    archived --> draft: восстановить
```

Вакансия создаётся сразу в статусе «На модерации»; любое изменение снова отправляет её на модерацию;
из архива восстанавливается на модерацию.

### Жизненный цикл отклика

```mermaid
stateDiagram-v2
    [*] --> sent: соискатель откликнулся
    sent --> viewed: работодатель открыл
    sent --> invited
    viewed --> invited: приглашение
    sent --> rejected
    viewed --> rejected: отказ
    sent --> withdrawn: соискатель отозвал
    viewed --> withdrawn
    withdrawn --> sent: повторный отклик
```

Отозвать отклик можно до решения работодателя (статусы «Отправлен» и «Просмотрен»).

## API

Полное описание с примерами доступно в Swagger UI: `/docs` (и `/openapi.json`). Основные группы:

| Префикс | Назначение |
|---|---|
| `/api/auth` | регистрация, подтверждение, вход по паролю и по коду, сброс и смена пароля, выход, текущий пользователь |
| `/api/profile`, `/api/companies/{id}` | профили, фото и логотип, публичная страница компании |
| `/api/my/resumes`, `/api/resumes` | резюме соискателя и поиск резюме |
| `/api/my/vacancies`, `/api/vacancies` | вакансии работодателя и поиск вакансий |
| `/api/responses`, `/api/my/responses`, `/api/employer/responses` | отклики |
| `/api/favorites` | избранное |
| `/api/directories` | справочники |
| `/api/admin` | статистика, модерация, пользователи, ведение справочников |

## Соответствие требованиям ТЗ

| Пункт ТЗ | Реализация |
|---|---|
| 4.1.1 Регистрация по e-mail или телефону с подтверждением кодом или ссылкой | `/api/auth/register`, `/api/auth/verify`; письмо содержит код и ссылку, SMS — код |
| 4.1.1 Выбор роли | при регистрации только «Соискатель» / «Работодатель» |
| 4.1.1 Восстановление и сброс пароля | `/api/auth/send-code` + `/api/auth/password/reset`, смена пароля в профиле |
| 4.1.2 Конструктор резюме и статусы | страницы «Мои резюме», редактор резюме; 6 статусов |
| 4.1.2 Отклики соискателя, отзыв | страница вакансии, «Мои отклики» |
| 4.1.3 Профиль компании | страница «Компания», публичная страница `/company?id=` |
| 4.1.3 Вакансии и их статусы | «Мои вакансии», редактор вакансии |
| 4.1.3 Поиск резюме, избранное, контакты по настройкам видимости | «Резюме», ★, правила в `services/access.py` |
| 4.1.3 Работа с откликами | «Отклики»: просмотр, приглашение, отказ, сообщение кандидату |
| 4.1.3 Только свои вакансии и профиль | проверки владельца во всех изменяющих запросах |
| 4.1.4 Поиск, фильтры, сортировка | `/api/vacancies`, `/api/resumes`: город, вилка зарплаты, график, занятость, опыт, отрасль, навыки; сортировка по дате и зарплате |
| 4.1.5 Уведомления по e-mail | `services/notifications.py`: новый отклик, смена статуса, результат модерации |
| 4.1.6 Модерация с причиной, блокировка, справочники | страницы «Модерация», «Пользователи», «Справочники» |
| 4.1.7 Хранение фото и логотипов | `/media`, том `media_data`, входит в резервную копию |
| 4.2 Целостность данных, резервное копирование | транзакции и ограничения PostgreSQL; ежедневный бэкап, хранение 14 дней, `verify-restore.sh` |
| 4.3 Браузеры и адаптивность | Bootstrap 5, вёрстка проверена на ширине 390 px и 1280 px |
| 4.5 Совместимость | HTML/CSS/JS, Python + FastAPI, PostgreSQL, Docker |
| 4.7 HTTPS, хеши паролей, роли | nginx + TLS, bcrypt, проверка ролей |
| 5 Документация | `docs/tz.md`, этот документ, `docs/admin-guide.md`, `docs/user-guide.md` |
