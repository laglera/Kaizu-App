#!/usr/bin/env bash
# Prueba de restauración: restaura el backup más reciente en una base de datos temporal
# y comprueba que las tablas están ahí. Debe ejecutarse antes de abrir el MVP al público
# y de forma periódica después (DECISIONS.md §7).
set -euo pipefail

cd "$(dirname "$0")/.."
[ -f .env ] && set -a && . ./.env && set +a

DB_USER="${POSTGRES_USER:-kaizu}"
CONTAINER="${DB_CONTAINER:-kaizu-db}"
OUT_DIR="${BACKUP_DIR:-backups}"
TEST_DB="kaizu_restore_test_$(date -u +%s)"

BACKUP_FILE="$(ls -1t "${OUT_DIR}"/kaizu-*.dump 2>/dev/null | head -1 || true)"
if [ -z "$BACKUP_FILE" ]; then
  echo "No hay backups en ${OUT_DIR}/. Ejecuta 'make backup' primero." >&2
  exit 1
fi

echo "Restaurando ${BACKUP_FILE} en la base de datos temporal ${TEST_DB}..."

cleanup() {
  docker exec "$CONTAINER" dropdb -U "$DB_USER" --if-exists "$TEST_DB" >/dev/null 2>&1 || true
}
trap cleanup EXIT

docker exec "$CONTAINER" createdb -U "$DB_USER" "$TEST_DB"
docker exec -i "$CONTAINER" pg_restore -U "$DB_USER" -d "$TEST_DB" --no-owner < "$BACKUP_FILE"

TABLES="$(docker exec "$CONTAINER" psql -U "$DB_USER" -d "$TEST_DB" -tAc \
  "SELECT count(*) FROM information_schema.tables WHERE table_schema='public'")"

echo "Tablas restauradas: ${TABLES}"
if [ "$TABLES" -lt 1 ]; then
  echo "FALLO: la restauración no produjo ninguna tabla." >&2
  exit 1
fi

# La tabla de versión de Alembic debe viajar en el backup: sin ella, la base restaurada
# no sabe en qué migración está y el siguiente 'alembic upgrade' la rompería.
VERSION="$(docker exec "$CONTAINER" psql -U "$DB_USER" -d "$TEST_DB" -tAc \
  "SELECT version_num FROM alembic_version" 2>/dev/null || true)"
if [ -z "$VERSION" ]; then
  echo "FALLO: el backup no contiene alembic_version." >&2
  exit 1
fi

echo "Versión de esquema restaurada: ${VERSION}"
echo "Prueba de restauración superada."
