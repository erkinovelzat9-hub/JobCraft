# Руководство администратора JobCraft

Развёртывание, настройка, резервное копирование и обслуживание платформы.

## 1. Требования к серверу

- Linux: Ubuntu Server 22.04 LTS или Debian 12; CPU от 4 ядер, RAM от 8 ГБ, SSD от 100 ГБ (ТЗ, п. 4.4).
- Docker Engine 24+ и Docker Compose v2.24+ (`docker compose version`).
- Доменное имя, указывающее на сервер (для сертификата Let's Encrypt), открытые порты 80 и 443.

Установка Docker на Ubuntu/Debian:

```bash
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER   # перелогиньтесь после этого
```

## 2. Первый запуск

```bash
git clone https://github.com/erkinovelzat9-hub/JobCraft.git /opt/jobcraft
cd /opt/jobcraft
cp .env.example .env
```

Отредактируйте `.env`. Обязательно:

| Переменная | Что указать |
|---|---|
| `POSTGRES_PASSWORD` | длинный случайный пароль БД |
| `JWT_SECRET_KEY` | случайная строка от 32 символов: `openssl rand -hex 32` |
| `APP_BASE_URL` | публичный адрес, например `https://jobcraft.example.com` (используется в ссылках в письмах) |
| `SERVER_NAME` | домен без протокола, например `jobcraft.example.com` |
| `SMTP_*` | почтовый сервер для уведомлений и кодов (см. раздел 4) |

### 2.1. Сертификат HTTPS

**Вариант А — Let's Encrypt (боевой сервер).**

1. Временно положите самоподписанный сертификат, чтобы nginx смог стартовать:
   `./deploy/certs/generate-self-signed.sh jobcraft.example.com`
2. Запустите систему (раздел 2.2).
3. Получите сертификат:
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.prod.yml run --rm certbot \
     certonly --webroot -w /var/www/certbot -d jobcraft.example.com --email admin@example.com --agree-tos --no-eff-email
   ```
4. В `.env` укажите каталог Let's Encrypt и пути к файлам внутри контейнера, затем перезапустите nginx:
   ```env
   CERTS_DIR=./deploy/letsencrypt
   SSL_CERT=/etc/nginx/certs/live/jobcraft.example.com/fullchain.pem
   SSL_KEY=/etc/nginx/certs/live/jobcraft.example.com/privkey.pem
   ```
   `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d nginx`
5. Продление (раз в месяц через cron на сервере):
   ```cron
   0 4 1 * * cd /opt/jobcraft && docker compose -f docker-compose.yml -f docker-compose.prod.yml run --rm certbot renew && docker compose -f docker-compose.yml -f docker-compose.prod.yml exec nginx nginx -s reload
   ```

**Вариант Б — самоподписанный сертификат (стенд, демонстрация).**
`./deploy/certs/generate-self-signed.sh localhost` — браузер покажет предупреждение о сертификате.

### 2.2. Запуск

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.yml -f docker-compose.prod.yml ps
```

Запускаются сервисы:

| Сервис | Назначение |
|---|---|
| `db` | PostgreSQL 16, данные в томе `postgres_data`, наружу не открыт |
| `api` | приложение; при старте применяет миграции и заполняет справочники |
| `nginx` | HTTPS на портах 80/443 |
| `backup` | резервное копирование по расписанию |

### 2.3. Администратор

Администратора нельзя зарегистрировать через сайт. Создайте его командой:

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml exec api \
  python -m app.cli create-admin admin@example.com 'СложныйПароль123'
```

После входа администратор видит разделы «Модерация», «Пользователи», «Справочники».

> Для краткости дальше `dc` означает `docker compose -f docker-compose.yml -f docker-compose.prod.yml`.
> Можно добавить в `~/.bashrc`: `alias dc='docker compose -f docker-compose.yml -f docker-compose.prod.yml'`.

## 3. Режим разработки

```bash
cp .env.example .env    # задайте POSTGRES_PASSWORD и JWT_SECRET_KEY
docker compose up --build
```

Сайт откроется на http://localhost:8000, БД доступна на порту 5433. Письма и коды подтверждения
не отправляются, а пишутся в журнал: `docker compose logs -f api`.

## 4. Настройка уведомлений

### 4.1. E-mail (SMTP)

```env
SMTP_HOST=smtp.yandex.ru
SMTP_PORT=465
SMTP_SSL=true
SMTP_STARTTLS=false
SMTP_USER=no-reply@example.com
SMTP_PASSWORD=пароль-приложения
SMTP_FROM=JobCraft <no-reply@example.com>
```

Для порта 587 используйте `SMTP_SSL=false`, `SMTP_STARTTLS=true`. Если `SMTP_HOST` пуст, письма
пишутся в журнал контейнера `api`. После изменения `.env`: `dc up -d api`.

Письма отправляются: код и ссылка подтверждения регистрации, код входа, код сброса пароля,
новый отклик (работодателю), смена статуса отклика (соискателю), результат модерации (автору).

### 4.2. SMS

Коды для входа и регистрации по телефону отправляются через HTTP-шлюз:
`POST SMS_GATEWAY_URL` с телом `{"to": "+77011234567", "text": "..."}` и заголовком
`Authorization: Bearer SMS_GATEWAY_TOKEN`. Если ваш провайдер ожидает другой формат, измените функцию
`send_sms` в `app/services/messaging.py`. Без `SMS_GATEWAY_URL` SMS пишутся в журнал.

### 4.3. Подтверждение регистрации

`REQUIRE_VERIFICATION=true` (по умолчанию) — пользователь не может войти по паролю, пока не введёт код.
Для демонстрационного стенда без почты можно выключить: `REQUIRE_VERIFICATION=false`.

## 5. Резервное копирование и восстановление

Требования ТЗ (п. 4.2): копия не реже 1 раза в сутки, хранение не менее 14 дней, восстановление не
более 4 часов, проверка восстановления не реже 1 раза в квартал.

### 5.1. Как работает

Сервис `backup` при старте делает копию, затем по расписанию `BACKUP_CRON` (по умолчанию `0 3 * * *`,
ежедневно в 03:00 по `TZ`) запускает `deploy/backup/backup.sh`:

- `jobcraft_db_ГГГГММДД_ЧЧММСС.dump` — дамп БД (`pg_dump -Fc`), после создания проверяется чтением;
- `jobcraft_media_ГГГГММДД_ЧЧММСС.tar.gz` — архив фото и логотипов;
- копии старше `BACKUP_RETENTION_DAYS` (14) дней удаляются.

Копии лежат на сервере в `BACKUP_HOST_DIR` (по умолчанию `./backups`). **Обязательно** копируйте
этот каталог на другой сервер или в облачное хранилище, например через cron:

```cron
30 3 * * * rsync -a --delete /opt/jobcraft/backups/ backup-host:/srv/jobcraft-backups/
```

Журнал копирования: `dc logs backup`. Внеочередная копия: `dc exec backup backup.sh`.

### 5.2. Восстановление

```bash
dc stop api nginx                                 # остановить запись в БД
dc exec backup ls -1t /backups                    # выбрать копию
dc exec backup restore.sh                         # из последней копии
# или из конкретной:
dc exec backup restore.sh /backups/jobcraft_db_20261221_030000.dump
dc start api nginx
```

`restore.sh` заменяет данные БД в одной транзакции и распаковывает архив файлов той же даты.
Время восстановления базы объёмом несколько гигабайт — минуты, что укладывается в норматив 4 часа.

Если сервер утрачен полностью: разверните систему по разделу 2 на новом сервере, скопируйте файлы
копий в `./backups` и выполните восстановление.

### 5.3. Ежеквартальная проверка восстановления

```bash
dc exec backup verify-restore.sh
```

Скрипт разворачивает последнюю копию во временную БД `jobcraft_restore_check`, выводит число записей
в основных таблицах и время восстановления, затем удаляет временную БД. Рабочие данные не затрагиваются.
Результат проверки занесите в журнал эксплуатации. Напоминание можно поставить в cron:

```cron
0 10 1 1,4,7,10 * cd /opt/jobcraft && docker compose -f docker-compose.yml -f docker-compose.prod.yml exec -T backup verify-restore.sh >> /var/log/jobcraft-restore-check.log 2>&1
```

## 6. Обновление версии

```bash
cd /opt/jobcraft
dc exec backup backup.sh          # копия перед обновлением
git pull
dc up -d --build                  # api при старте применит новые миграции Alembic
```

Откат миграции на одну версию: `dc exec api alembic downgrade -1`.

## 7. Мониторинг и журналы

- Состояние: `dc ps` (у `api` и `db` есть проверки здоровья), `curl -k https://<домен>/api/health`.
- Журналы: `dc logs -f api`, `dc logs nginx`, `dc logs backup`.
- Все сервисы перезапускаются автоматически (`restart: unless-stopped`) после сбоя или перезагрузки
  сервера, что обеспечивает режим 24/7. Данные БД пишутся с журналом транзакций PostgreSQL (WAL),
  поэтому сохраняют целостность при сбоях ОС.

## 8. Работа в панели администратора

- **Модерация.** Вкладки «Вакансии» и «Резюме» показывают очередь. «Одобрить» публикует объект;
  «Отклонить» требует указать причину — автор получит её в письме и увидит в личном кабинете.
- **Пользователи.** Поиск по e-mail, телефону, имени или компании; фильтры по роли и статусу.
  Блокировка требует причину и действует сразу: пользователь выходит из системы, его вакансии и резюме
  скрываются из поиска. Администраторов заблокировать нельзя.
- **Справочники.** Города, отрасли и ключевые навыки: добавление, переименование, удаление.
  При удалении значение очищается в резюме и вакансиях. Навыки, которые пользователи вводят сами,
  тоже попадают в справочник — периодически просматривайте его.

## 9. Частые проблемы

| Симптом | Решение |
|---|---|
| `nginx` перезапускается, в журнале `cannot load certificate` | нет файлов `fullchain.pem`/`privkey.pem` в `CERTS_DIR` — см. раздел 2.1 |
| `nginx`: `socket() [::]:80 failed` | на сервере выключен IPv6 — конфигурация по умолчанию слушает только IPv4 |
| Письма не приходят | проверьте `SMTP_*`, журнал `dc logs api | grep -i smtp` |
| Первая миграция падает: таблица уже существует | БД создана старой версией без Alembic; на стенде удалите том `dc down -v` |
| Не загружаются фото (413) | файл больше 5 МБ; лимит — `MAX_UPLOAD_MB` и `client_max_body_size` в nginx |
