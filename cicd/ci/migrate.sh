#!/usr/bin/env bash
# alembic upgrade head on a server database, as the migrations role.
# DATABASE_URL_APP is passed too: the migration 20260418_add_oauth_tokens_table
# grants the app role access to oauth_tokens, and skips it silently if the
# variable is missing (docs/database/README.md).
#
# In: DB_HOST DB_PORT DB_NAME DB_APP_USER DB_APP_PASSWORD
#     DB_MIGRATIONS_USER DB_MIGRATIONS_PASSWORD
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
REPO_DIR=$(cd "$SCRIPT_DIR/../.." && pwd)
# shellcheck source=cicd/ci/db-urls.sh
source "$SCRIPT_DIR/db-urls.sh"

build_db_urls --with-migrations

cd "$REPO_DIR/backend"
# uv installs the same pinned requirements as pip, in seconds (F9-08)
pip install --quiet --root-user-action=ignore uv==0.13.12
uv venv /tmp/venv-migrate
uv pip install --quiet --python /tmp/venv-migrate/bin/python -r requirements.txt
echo "Database $DB_NAME on $DB_HOST: revision before"
/tmp/venv-migrate/bin/python -m alembic current
/tmp/venv-migrate/bin/python -m alembic upgrade head
echo "Revision after"
/tmp/venv-migrate/bin/python -m alembic current
