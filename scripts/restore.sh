#!/bin/sh
# Replaces the database with a backup. Usage: scripts/restore.sh backups/FILE.dump
# Everything happens in one step: if anything fails, the database stays as it was.
set -eu
[ -s "${1:-}" ] || { echo "Usage: $0 backups/FILE.dump" >&2; exit 1; }
printf 'This replaces everything in the database. Type yes to go on: '; read -r a; [ "$a" = yes ] || exit 1
umask 077; t="$(mktemp)"; trap 'rm -f "$t"' EXIT
# A newer pg_dump writes one setting that an older server does not know. It has no meaning for a restore.
if [ -n "${DATABASE_URL:-}" ]; then
  pg_restore --clean --if-exists --no-owner -f - "$1" > "$t"; sed -i.bak '/^SET transaction_timeout/d' "$t"; rm -f "$t.bak"
  psql -q -X -1 -v ON_ERROR_STOP=1 -o /dev/null -f "$t" "$DATABASE_URL"
else
  docker compose exec -T db pg_restore --clean --if-exists --no-owner -f - < "$1" > "$t"
  docker compose exec -T db psql -q -X -1 -v ON_ERROR_STOP=1 -o /dev/null -U synaptik synaptik < "$t"
fi
echo Restored
