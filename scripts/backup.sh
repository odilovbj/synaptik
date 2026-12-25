#!/bin/sh
# Saves the database to backups/ and keeps the newest 14 files. Run daily with cron. Restore with scripts/restore.sh FILE.
set -eu
cd "$(dirname "$0")/.."; mkdir -p backups; umask 077
f="backups/synaptik-$(date +%Y%m%d-%H%M%S).dump"
if [ -n "${DATABASE_URL:-}" ]; then pg_dump -Fc "$DATABASE_URL" > "$f.part"; else docker compose exec -T db pg_dump -U synaptik -Fc synaptik > "$f.part"; fi
[ -s "$f.part" ] || { echo "The backup is empty" >&2; rm -f "$f.part"; exit 1; }
mv "$f.part" "$f"; ls -1t backups/*.dump | tail -n +15 | while read -r old; do rm -f "$old"; done; echo "$f"
