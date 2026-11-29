#!/usr/bin/env bash
# Backup of the server database BEFORE the migrations (F8-07), step
# db-backup of .woodpecker/production.yaml (image postgres:15, the same major
# version as the server). pg_dump -Fc over the network, as the migrations
# role (it owns the tables, so it reads all of them): the dump lands in
# db-backup/ of the workspace, mode 600; db-backup-store.sh copies it to the
# server. Any failure stops the pipeline before "migrate".
#
# In: DB_HOST DB_PORT DB_NAME DB_MIGRATIONS_USER DB_MIGRATIONS_PASSWORD
# Out: db-backup/<db>-<UTC timestamp>-<commit>.dump
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
REPO_DIR=$(cd "$SCRIPT_DIR/../.." && pwd)
# shellcheck source=cicd/ci/db-urls.sh
source "$SCRIPT_DIR/db-urls.sh"  # for require

require DB_HOST DB_PORT DB_NAME DB_MIGRATIONS_USER DB_MIGRATIONS_PASSWORD

out_dir="$REPO_DIR/db-backup"
rm -rf "$out_dir"
mkdir "$out_dir"
chmod 700 "$out_dir"
umask 077

commit=${CI_COMMIT_SHA:-unknown}
name="${DB_NAME}-$(date -u +%Y%m%dT%H%M%SZ)-${commit:0:7}.dump"
partial="$out_dir/$name.partial"
trap 'rm -f "$partial"' EXIT

echo "Backup of $DB_NAME on $DB_HOST before the migrations"
PGPASSWORD=$DB_MIGRATIONS_PASSWORD pg_dump -Fc --no-password \
  -h "$DB_HOST" -p "$DB_PORT" -U "$DB_MIGRATIONS_USER" -d "$DB_NAME" -f "$partial"

# A dump that cannot be listed cannot be restored: do not trust it
if [ ! -s "$partial" ] || ! pg_restore --list "$partial" > /dev/null; then
  echo "ERRORE: il dump di $DB_NAME è vuoto o non leggibile: le migrazioni non partono" >&2
  exit 1
fi

mv "$partial" "$out_dir/$name"
ls -l "$out_dir"
echo "OK: $name"
