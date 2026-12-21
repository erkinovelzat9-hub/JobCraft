#!/bin/sh
# Восстановление БД JobCraft из резервной копии.
#   restore.sh                       — из последней копии
#   restore.sh /backups/jobcraft_db_20260101_030000.dump [media.tar.gz]
# ВНИМАНИЕ: текущие данные БД будут заменены.
set -eu

BACKUP_DIR="${BACKUP_DIR:-/backups}"
MEDIA_DIR="${MEDIA_DIR:-/media}"
DB_FILE="${1:-$(ls -1t "$BACKUP_DIR"/jobcraft_db_*.dump 2>/dev/null | head -n1)}"
[ -n "$DB_FILE" ] && [ -f "$DB_FILE" ] || { echo "Файл резервной копии не найден"; exit 1; }
export PGPASSWORD="$POSTGRES_PASSWORD"

echo "Восстанавливаем БД из $DB_FILE ..."
pg_restore -h "${POSTGRES_HOST:-db}" -p "${POSTGRES_PORT:-5432}" -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  --clean --if-exists --no-owner --single-transaction "$DB_FILE"

MEDIA_FILE="${2:-$(echo "$DB_FILE" | sed 's/jobcraft_db_\(.*\)\.dump/jobcraft_media_\1.tar.gz/')}"
if [ -f "$MEDIA_FILE" ] && [ -d "$MEDIA_DIR" ]; then
  echo "Восстанавливаем файлы из $MEDIA_FILE ..."
  tar -xzf "$MEDIA_FILE" -C "$MEDIA_DIR"
fi
echo "Готово."
