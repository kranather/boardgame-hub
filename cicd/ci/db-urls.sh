# shellcheck shell=bash
# Sourced by the pipeline scripts: builds DATABASE_URL_APP and
# DATABASE_URL_MIGRATIONS from the DB_* variables (.woodpecker/production.yaml)
# and the two password secrets. The passwords are URL-encoded, so any
# character works (the old .drone.yml put them in the URL as they were).
#
# In:  DB_HOST DB_PORT DB_NAME DB_APP_USER DB_APP_PASSWORD
#      DB_MIGRATIONS_USER DB_MIGRATIONS_PASSWORD (only with --with-migrations)
# Out: DATABASE_URL_APP, and DATABASE_URL_MIGRATIONS with --with-migrations

# urlencode <text>: every byte outside A-Z a-z 0-9 . _ ~ - becomes %XX
urlencode() {
  local LC_ALL=C text=$1 out="" char hex i
  for ((i = 0; i < ${#text}; i++)); do
    char=${text:i:1}
    case "$char" in
      [A-Za-z0-9._~-]) out+=$char ;;
      *) printf -v hex '%%%02X' "'$char"; out+=$hex ;;
    esac
  done
  printf '%s' "$out"
}

# require <name>...: fails if a variable is missing or empty
require() {
  local name
  for name in "$@"; do
    if [ -z "${!name:-}" ]; then
      echo "ERRORE: la variabile $name è vuota (segreto mancante in Woodpecker?)" >&2
      return 1
    fi
  done
}

# db_url <user> <password>
db_url() {
  printf 'postgresql+asyncpg://%s:%s@%s:%s/%s' \
    "$(urlencode "$1")" "$(urlencode "$2")" "$DB_HOST" "$DB_PORT" "$DB_NAME"
}

build_db_urls() {
  require DB_HOST DB_PORT DB_NAME DB_APP_USER DB_APP_PASSWORD || return 1
  DATABASE_URL_APP=$(db_url "$DB_APP_USER" "$DB_APP_PASSWORD")
  export DATABASE_URL_APP
  if [ "${1:-}" = --with-migrations ]; then
    require DB_MIGRATIONS_USER DB_MIGRATIONS_PASSWORD || return 1
    DATABASE_URL_MIGRATIONS=$(db_url "$DB_MIGRATIONS_USER" "$DB_MIGRATIONS_PASSWORD")
    export DATABASE_URL_MIGRATIONS
  fi
}
