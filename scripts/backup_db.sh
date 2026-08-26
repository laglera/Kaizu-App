#!/usr/bin/env bash
# Vuelca la base de datos a un fichero comprimido en backups/.
#
# En producción esto lo cubre el PITR del proveedor gestionado; este script existe para
# el volcado diario cifrado a bucket y, sobre todo, para poder ejecutar la prueba de
# restauración (scripts/restore_test.sh). Un backup que nunca se ha restaurado no es un
# backup (DECISIONS.md §7).
set -euo pipefail

cd "$(dirname "$0")/.."
[ -f .env ] && set -a && . ./.env && set +a

DB_USER="${POSTGRES_USER:-kaizu}"
DB_NAME="${POSTGRES_DB:-kaizu}"
CONTAINER="${DB_CONTAINER:-kaizu-db}"
OUT_DIR="${BACKUP_DIR:-backups}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_FILE="${OUT_DIR}/kaizu-${STAMP}.dump"

mkdir -p "$OUT_DIR"

if ! docker ps --format '{{.Names}}' | grep -qx "$CONTAINER"; then
  echo "El contenedor $CONTAINER no está en marcha. Levántalo con 'make up'." >&2
  exit 1
fi

# Formato custom (-Fc): comprimido y restaurable con pg_restore de forma selectiva.
docker exec "$CONTAINER" pg_dump -U "$DB_USER" -d "$DB_NAME" -Fc > "$OUT_FILE"

SIZE="$(du -h "$OUT_FILE" | cut -f1)"
echo "Backup escrito en ${OUT_FILE} (${SIZE})"

# Rotación: se conservan los 7 más recientes.
KEEP="${BACKUP_KEEP:-7}"
ls -1t "${OUT_DIR}"/kaizu-*.dump 2>/dev/null | tail -n +$((KEEP + 1)) | while read -r old; do
  echo "Eliminando backup antiguo: ${old}"
  rm -f "$old"
done
