#!/usr/bin/env bash
# After the migrations: can the app role read and write every table?
# Runs docs/database/check_app_privileges.sql as the migrations role and
# fails the pipeline if the schema is empty or anything is missing or in
# excess (docs/database/README.md).
#
# In: DB_HOST DB_PORT DB_NAME DB_APP_USER DB_MIGRATIONS_USER DB_MIGRATIONS_PASSWORD
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
REPO_DIR=$(cd "$SCRIPT_DIR/../.." && pwd)
# shellcheck source=cicd/ci/db-urls.sh
source "$SCRIPT_DIR/db-urls.sh"  # for require

require DB_HOST DB_PORT DB_NAME DB_APP_USER DB_MIGRATIONS_USER DB_MIGRATIONS_PASSWORD

# -At: no headers, no "(0 rows)": the first line is the number of tables,
# every other line is a problem (table|missing privilege, or a right the
# app role must not have).
output=$(PGPASSWORD=$DB_MIGRATIONS_PASSWORD psql -X -At \
  -h "$DB_HOST" -p "$DB_PORT" -U "$DB_MIGRATIONS_USER" -d "$DB_NAME" \
  -v app="$DB_APP_USER" -f "$REPO_DIR/docs/database/check_app_privileges.sql")

tables=$(head -n 1 <<< "$output")
problems=$(tail -n +2 <<< "$output")

if ! [[ "$tables" =~ ^[0-9]+$ ]] || [ "$tables" -eq 0 ]; then
  echo "ERRORE: nessuna tabella in $DB_NAME: le migrazioni non sono state applicate" >&2
  exit 1
fi
if [ -n "$problems" ]; then
  echo "ERRORE: permessi del ruolo $DB_APP_USER da correggere (docs/database/README.md):" >&2
  echo "$problems" >&2
  exit 1
fi
echo "OK: $DB_APP_USER legge e scrive tutte le $tables tabelle di $DB_NAME"
