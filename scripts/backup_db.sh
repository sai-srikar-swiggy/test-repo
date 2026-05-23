#!/usr/bin/env bash
# Backup PostgreSQL database to ./backups/
# Usage: ./scripts/backup_db.sh [output_dir]
set -euo pipefail

BACKUP_DIR="${1:-./backups}"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
FILENAME="trading_terminal_${TIMESTAMP}.sql.gz"
OUTPUT="${BACKUP_DIR}/${FILENAME}"

GREEN='\033[0;32m'
RED='\033[0;31m'
NC='\033[0m'

info()  { echo -e "${GREEN}[backup]${NC} $*"; }
error() { echo -e "${RED}[backup]${NC} $*"; exit 1; }

# ── Load env vars ─────────────────────────────────────────────────────────────

if [ -f .env ]; then
    # Export only POSTGRES_* and DB_* variables, ignoring comments and blanks
    set -a
    # shellcheck disable=SC1091
    source <(grep -E '^(POSTGRES_|DB_)' .env | grep -v '^#')
    set +a
fi

PGHOST="${POSTGRES_HOST:-localhost}"
PGPORT="${POSTGRES_PORT:-5432}"
PGDATABASE="${POSTGRES_DB:-trading_terminal}"
PGUSER="${POSTGRES_USER:-trader}"
PGPASSWORD="${POSTGRES_PASSWORD:-}"

if [ -z "$PGPASSWORD" ]; then
    error "POSTGRES_PASSWORD is not set. Add it to .env or export it before running this script."
fi

# ── Backup ────────────────────────────────────────────────────────────────────

mkdir -p "$BACKUP_DIR"

info "Starting backup of ${PGDATABASE} → ${OUTPUT}"

# pg_dump runs inside the postgres container if it is running, falls back to local pg_dump
if docker compose ps postgres 2>/dev/null | grep -q "running\|Up"; then
    docker compose exec -T postgres \
        pg_dump -U "$PGUSER" -d "$PGDATABASE" --no-password \
        | gzip > "$OUTPUT"
elif command -v pg_dump >/dev/null 2>&1; then
    PGPASSWORD="$PGPASSWORD" pg_dump \
        -h "$PGHOST" -p "$PGPORT" -U "$PGUSER" -d "$PGDATABASE" \
        | gzip > "$OUTPUT"
else
    error "Neither 'docker compose' postgres container nor local pg_dump found."
fi

SIZE=$(du -sh "$OUTPUT" | cut -f1)
info "Backup complete: ${OUTPUT} (${SIZE})"

# ── Prune old backups (keep last 14) ─────────────────────────────────────────

KEEP=14
COUNT=$(find "$BACKUP_DIR" -name "trading_terminal_*.sql.gz" | wc -l | tr -d ' ')
if [ "$COUNT" -gt "$KEEP" ]; then
    TO_DELETE=$(( COUNT - KEEP ))
    info "Pruning ${TO_DELETE} old backup(s) (keeping last ${KEEP}) …"
    find "$BACKUP_DIR" -name "trading_terminal_*.sql.gz" \
        | sort \
        | head -n "$TO_DELETE" \
        | xargs rm -f
fi

info "Done. ${BACKUP_DIR} contains $(find "$BACKUP_DIR" -name "*.sql.gz" | wc -l | tr -d ' ') backup(s)."
