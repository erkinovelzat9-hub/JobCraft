#!/bin/sh
# Проверка восстановления (ТЗ: не реже 1 раза в квартал).
# Разворачивает последнюю копию во временную БД, проверяет таблицы и удаляет её.
# Рабочая БД не затрагивается.
set -eu

BACKUP_DIR="${BACKUP_DIR:-/backups}"
DB_FILE="${1:-$(ls -1t "$BACKUP_DIR"/jobcraft_db_*.dump 2>/dev/null | head -n1)}"
[ -n "$DB_FILE" ] && [ -f "$DB_FILE" ] || { echo "Файл резервной копии не найден"; exit 1; }
export PGPASSWORD="$POSTGRES_PASSWORD"
HOST="${POSTGRES_HOST:-db}"; PORT="${POSTGRES_PORT:-5432}"
CHECK_DB="jobcraft_restore_check"

START=$(date +%s)
psql -h "$HOST" -p "$PORT" -U "$POSTGRES_USER" -d postgres -qc "DROP DATABASE IF EXISTS $CHECK_DB" -c "CREATE DATABASE $CHECK_DB"
pg_restore -h "$HOST" -p "$PORT" -U "$POSTGRES_USER" -d "$CHECK_DB" --no-owner --exit-on-error "$DB_FILE"

echo "Копия: $DB_FILE"
for t in users resumes vacancies responses alembic_version; do
  n=$(psql -h "$HOST" -p "$PORT" -U "$POSTGRES_USER" -d "$CHECK_DB" -tAc "SELECT count(*) FROM $t")
  echo "  $t: $n"
done
psql -h "$HOST" -p "$PORT" -U "$POSTGRES_USER" -d postgres -qc "DROP DATABASE $CHECK_DB"
echo "Проверка восстановления пройдена за $(( $(date +%s) - START )) с."
