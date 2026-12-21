#!/bin/sh
# Резервная копия БД JobCraft (pg_dump, формат custom) и загруженных файлов.
# Хранит копии BACKUP_RETENTION_DAYS дней (по умолчанию 14, как требует ТЗ).
set -eu

BACKUP_DIR="${BACKUP_DIR:-/backups}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-14}"
MEDIA_DIR="${MEDIA_DIR:-/media}"
STAMP="$(date +%Y%m%d_%H%M%S)"

mkdir -p "$BACKUP_DIR"
export PGPASSWORD="$POSTGRES_PASSWORD"

DB_FILE="$BACKUP_DIR/jobcraft_db_$STAMP.dump"
pg_dump -h "${POSTGRES_HOST:-db}" -p "${POSTGRES_PORT:-5432}" -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  --format=custom --compress=9 --no-owner --file="$DB_FILE.part"
mv "$DB_FILE.part" "$DB_FILE"
# Проверяем, что архив читается
pg_restore --list "$DB_FILE" > /dev/null

if [ -d "$MEDIA_DIR" ]; then
  tar -czf "$BACKUP_DIR/jobcraft_media_$STAMP.tar.gz" -C "$MEDIA_DIR" .
fi

# Удаляем копии старше срока хранения
find "$BACKUP_DIR" -name 'jobcraft_*' -type f -mtime +"$RETENTION_DAYS" -print -delete

echo "$(date '+%F %T') Резервная копия создана: $DB_FILE ($(du -h "$DB_FILE" | cut -f1))"
