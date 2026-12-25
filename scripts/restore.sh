#!/bin/sh
# Replaces the database with a backup. Usage: scripts/restore.sh backups/FILE.dump
set -eu
[ -s "${1:-}" ] || { echo "Usage: $0 backups/FILE.dump" >&2; exit 1; }
printf 'This replaces everything in the database. Type yes to go on: '; read -r a; [ "$a" = yes ] || exit 1
if [ -n "${DATABASE_URL:-}" ]; then pg_restore --clean --if-exists --no-owner --single-transaction -d "$DATABASE_URL" "$1"; else docker compose exec -T db pg_restore -U synaptik --clean --if-exists --no-owner --single-transaction -d synaptik < "$1"; fi; echo Restored
