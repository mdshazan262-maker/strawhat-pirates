#!/bin/sh
set -eu

# Persistent volumes (Docker named volumes, Render disks, etc.) are usually
# mounted as root. Create the data directories and make them writable for the
# non-root app user before dropping privileges in the CMD.
DB_DIR="$(dirname "${DATABASE_PATH:-/app/storage/strawhat.db}")"
UPLOADS="${UPLOAD_DIR:-/app/storage/uploads}"
BACKUPS="${BACKUP_DIR:-/app/storage/backups}"

mkdir -p "$DB_DIR" "$UPLOADS" "$UPLOADS/thumbs" "$BACKUPS" 2>/dev/null || true

if [ "$(id -u)" = "0" ]; then
  chown -R appuser:appuser "$DB_DIR" "$UPLOADS" "$BACKUPS" 2>/dev/null || true
fi

exec "$@"
