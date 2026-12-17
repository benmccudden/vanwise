#!/usr/bin/env bash
# VanWise backup: consistent SQLite snapshot + uploads + secret key, tarred
# with a timestamp. Keeps BACKUP_KEEP_DAYS (default 30) of archives.
#
# Usage:  DATA_DIR=/srv/vanwise/data BACKUP_DIR=/srv/vanwise/backups ./deploy/backup.sh
# Cron:   30 3 * * *  cd /srv/vanwise && ./deploy/backup.sh >> backups/backup.log 2>&1
set -euo pipefail

DATA_DIR="${DATA_DIR:-./data}"
BACKUP_DIR="${BACKUP_DIR:-./backups}"
KEEP_DAYS="${BACKUP_KEEP_DAYS:-30}"

stamp="$(date +%Y%m%d-%H%M%S)"
dest="$BACKUP_DIR/$stamp"
mkdir -p "$dest"

python3 - "$DATA_DIR/app.db" "$dest/app.db" <<'PY'
import sqlite3, sys
src, dst = sqlite3.connect(sys.argv[1]), sqlite3.connect(sys.argv[2])
src.backup(dst)
dst.close(); src.close()
PY

if [ -d "$DATA_DIR/uploads" ]; then
  cp -a "$DATA_DIR/uploads" "$dest/uploads"
fi
if [ -f "$DATA_DIR/secret_key" ]; then
  cp -a "$DATA_DIR/secret_key" "$dest/secret_key"
fi

tar -czf "$BACKUP_DIR/vanwise-$stamp.tar.gz" -C "$BACKUP_DIR" "$stamp"
rm -rf "$dest"
find "$BACKUP_DIR" -maxdepth 1 -name 'vanwise-*.tar.gz' -mtime "+$KEEP_DAYS" -delete

echo "backup: $BACKUP_DIR/vanwise-$stamp.tar.gz"
