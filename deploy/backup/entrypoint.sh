#!/bin/sh
# Контейнер резервного копирования: запускает backup.sh по расписанию BACKUP_CRON (по умолчанию ежедневно в 03:00).
set -eu
SCHEDULE="${BACKUP_CRON:-0 3 * * *}"
export -p | grep -E '^export (POSTGRES_|BACKUP_|MEDIA_DIR|TZ)' > /etc/backup.env
echo "$SCHEDULE . /etc/backup.env && /usr/local/bin/backup.sh >> /proc/1/fd/1 2>&1" > /etc/crontabs/root
echo "Резервное копирование по расписанию: $SCHEDULE (хранение ${BACKUP_RETENTION_DAYS:-14} дней)"
# Первая копия сразу после запуска, чтобы не ждать ночи
/usr/local/bin/backup.sh || echo "Первая резервная копия не удалась, повторим по расписанию"
exec crond -f -l 8
