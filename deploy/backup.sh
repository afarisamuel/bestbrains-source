#!/bin/sh
# Back up the PostgreSQL database plus public and private uploads.
# Run from the project root:  ./deploy/backup.sh
set -eu

BACKUP_DIR="${BACKUP_DIR:-./backups}"
RETENTION_DAYS="${RETENTION_DAYS:-30}"
PROJECT="${COMPOSE_PROJECT_NAME:-bestbrains}"
STAMP="$(date +%Y%m%d-%H%M%S)"

mkdir -p "$BACKUP_DIR"

echo "Dumping database..."
docker compose exec -T db pg_dump -U "${DB_USER:-bestbrains}" "${DB_NAME:-bestbrains}" \
    | gzip > "$BACKUP_DIR/db-$STAMP.sql.gz"

echo "Archiving public uploads..."
docker run --rm \
    -v "${PROJECT}_media:/data:ro" \
    -v "$(cd "$BACKUP_DIR" && pwd)":/backup \
    alpine tar czf "/backup/media-$STAMP.tar.gz" -C /data .

echo "Archiving private admission documents..."
docker run --rm \
    -v "${PROJECT}_private_media:/data:ro" \
    -v "$(cd "$BACKUP_DIR" && pwd)":/backup \
    alpine tar czf "/backup/private-media-$STAMP.tar.gz" -C /data .

echo "Removing backups older than ${RETENTION_DAYS} days..."
find "$BACKUP_DIR" -type f -mtime "+${RETENTION_DAYS}" -delete

echo "Backup complete: $BACKUP_DIR/*-$STAMP.*"
