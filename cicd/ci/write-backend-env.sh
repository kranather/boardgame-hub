#!/usr/bin/env bash
# Writes the backend .env for a server (mode 600): configuration from the
# step environment (.woodpecker/production.yaml), secrets from Woodpecker.
# Variables: docs/ENVIRONMENT_VARIABLES.md.
#
#   bash cicd/ci/write-backend-env.sh <output file>
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=cicd/ci/db-urls.sh
source "$SCRIPT_DIR/db-urls.sh"

[ "$#" -eq 1 ] || { echo "uso: $(basename "$0") <file>" >&2; exit 2; }
out=$1

# Without these the server would start broken (or not start): fail here,
# before anything is deployed.
require APP_ENVIRONMENT
required=(APP_URL API_URL CORS_ORIGINS COOKIE_DOMAIN
  JWT_SECRET TOKEN_ENCRYPTION_KEY GOOGLE_CLIENT_ID GOOGLE_CLIENT_SECRET
  GOOGLE_REDIRECT_URI BGG_API_TOKEN)
if [ "$APP_ENVIRONMENT" = testing ]; then
  # The testing database has the emails of real users (the old production):
  # no Resend key there, so a test cannot write to real people. Sending
  # fails and is logged; registration and invites still work (F9-07).
  EMAIL_API_TOKEN=${EMAIL_API_TOKEN:-}
  SENDER_EMAIL_FROM=${SENDER_EMAIL_FROM:-}
  if [ -z "$EMAIL_API_TOKEN" ]; then
    echo "ATTENZIONE: testing senza EMAIL_API_TOKEN: nessuna email partirà" >&2
  fi
else
  required+=(EMAIL_API_TOKEN SENDER_EMAIL_FROM)
fi
require "${required[@]}"
# app URL only: no migrations credentials on the server
# shellcheck disable=SC2119
build_db_urls

# Logs still work without Seq (console only): a warning, not an error.
if [ -z "${SEQ_API_KEY:-}" ]; then
  echo "ATTENZIONE: SEQ_API_KEY vuota, i log non arriveranno a Seq" >&2
fi

# python-dotenv: a value in single quotes is taken literally ($, #, spaces).
# The only characters it cannot hold are a single quote and a newline.
line() {
  local name=$1 value=$2
  if [[ "$value" == *"'"* || "$value" == *$'\n'* ]]; then
    echo "ERRORE: il valore di $name contiene un apice o un a capo" >&2
    return 1
  fi
  printf "%s='%s'\n" "$name" "$value"
}

umask 077
{
  line ENVIRONMENT "$APP_ENVIRONMENT"
  line APP_URL "$APP_URL"
  line API_URL "$API_URL"
  line CORS_ORIGINS "$CORS_ORIGINS"
  line COOKIE_DOMAIN "$COOKIE_DOMAIN"
  line JWT_SECRET "$JWT_SECRET"
  line DATABASE_URL_APP "$DATABASE_URL_APP"
  line TOKEN_ENCRYPTION_KEY "$TOKEN_ENCRYPTION_KEY"
  line GOOGLE_CLIENT_ID "$GOOGLE_CLIENT_ID"
  line GOOGLE_CLIENT_SECRET "$GOOGLE_CLIENT_SECRET"
  line GOOGLE_REDIRECT_URI "$GOOGLE_REDIRECT_URI"
  line EMAIL_API_TOKEN "$EMAIL_API_TOKEN"
  line SENDER_EMAIL_FROM "$SENDER_EMAIL_FROM"
  line TOKEN_EXPIRY_HOURS "${TOKEN_EXPIRY_HOURS:-24}"
  line REGISTRATION_ENABLED "${REGISTRATION_ENABLED:-false}"
  line BGG_API_TOKEN "$BGG_API_TOKEN"
  line DEADLINE_SCHEDULER_DISABLED "${DEADLINE_SCHEDULER_DISABLED:-0}"
  line DEADLINE_SCHEDULER_INTERVAL_SECONDS "${DEADLINE_SCHEDULER_INTERVAL_SECONDS:-600}"
  line LOG_LEVEL "${LOG_LEVEL:-INFO}"
  line SEQ_URL "${SEQ_URL:-}"
  line SEQ_API_KEY "${SEQ_API_KEY:-}"
  line SEQ_MIN_LEVEL "${SEQ_MIN_LEVEL:-INFO}"
  line APP_VERSION "${APP_VERSION:-${CI_COMMIT_SHA:-unknown}}"
} > "$out"
chmod 600 "$out"
echo "Scritto $out ($(wc -l < "$out") variabili)"
