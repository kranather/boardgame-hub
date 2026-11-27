#!/usr/bin/env bash
# Writes frontend/.env for the React build. CRA puts these values into the
# bundle: nothing secret here (the Google client id is public).
#
#   bash cicd/ci/write-frontend-env.sh <output file>
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=cicd/ci/db-urls.sh
source "$SCRIPT_DIR/db-urls.sh"  # for require

[ "$#" -eq 1 ] || { echo "uso: $(basename "$0") <file>" >&2; exit 2; }

require REACT_APP_BACKEND_URL REACT_APP_ENV REACT_APP_ENABLE_REGISTRATION GOOGLE_CLIENT_ID

cat > "$1" <<EOF
REACT_APP_BACKEND_URL=$REACT_APP_BACKEND_URL
REACT_APP_IMPORT_POLL_INTERVAL_MS=${REACT_APP_IMPORT_POLL_INTERVAL_MS:-3000}
REACT_APP_ENABLE_REGISTRATION=$REACT_APP_ENABLE_REGISTRATION
REACT_APP_ENV=$REACT_APP_ENV
REACT_APP_GOOGLE_CLIENT_ID_WEB=$GOOGLE_CLIENT_ID
EOF
echo "Scritto $1"
