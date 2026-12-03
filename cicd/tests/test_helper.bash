# Shared setup for the deploy-script tests.
#
# The scripts run for real, from a tools folder laid out as on the server,
# inside a fake filesystem root ($ROOT). systemctl, sudo, python3, pip and
# curl are fakes put first in PATH: no server, no root, no network. Every fake
# call is appended to "$CALLS"; calls_log prints it with $ROOT stripped, so
# the paths are the real server paths.

# shellcheck disable=SC2034  # ENV_* and the helpers are used by the .bats files
CICD_DIR="$(cd "$BATS_TEST_DIRNAME/.." && pwd)"
REPO_DIR="$(cd "$CICD_DIR/.." && pwd)"

# The environment of deploy-backend.sh (production, CT 170):
# component, service, folder, port, user.
ENV_BACKEND="backend boardgame /opt/boardgame-hub/backend 8001 boardgame"

# The same, in testing (CT 171, F9-07): names with the -test ending.
ENV_BACKEND_TEST="backend boardgame-test /opt/boardgame-hub-test/backend 8001 boardgame-test"
NGINX_TESTING="boardgame-hub-test /opt/boardgame-hub-test/frontend 8001 boardgamehub-test.lan.kranather.eu api-test.lan.kranather.eu 192.168.1.168"

# deploy-nginx.sh in production (CT 170): site, frontend folder, backend
# port, app host, API host, reverse proxy (NPM).
NGINX_PRODUCTION="boardgame-hub /opt/boardgame-hub/frontend 8001 boardgamehub.kranather.eu api.kranather.eu 192.168.1.168"

# Called by setup() below, and by the .bats files that need their own setup().
common_setup() {
  # The bats step of the pipeline gets the variables of the manual run
  # (DEPLOY_ANY_BRANCH=yes) and those of the CI: a test sees only what it
  # sets, wherever it runs.
  # Every CI_* variable of Woodpecker (CI_COMMIT_*, CI_PIPELINE_*, CI_REPO...)
  # in one go, so that a new one read by a script cannot leak into the tests.
  unset "${!CI_@}"
  unset DEPLOY_ANY_BRANCH DEPLOY_HOST \
    APP_VERSION BIND_HOST NGINX_CONF SERVICE_FILE LOG_LEVEL SEQ_URL SEQ_API_KEY \
    SEQ_MIN_LEVEL TOKEN_EXPIRY_HOURS \
    DEADLINE_SCHEDULER_DISABLED DEADLINE_SCHEDULER_INTERVAL_SECONDS REGISTRATION_ENABLED \
    REACT_APP_IMPORT_POLL_INTERVAL_MS \
    REPO_URL RELEASE_DATE BACKUP_KEEP TRUSTED_PROXY GITHUB_TOKEN

  ROOT="$BATS_TEST_TMPDIR/root"
  FAKE_BIN="$BATS_TEST_TMPDIR/bin"
  CALLS="$BATS_TEST_TMPDIR/calls.log"
  UNITS="$BATS_TEST_TMPDIR/units"
  mkdir -p "$ROOT/etc/systemd/system" "$FAKE_BIN"
  : > "$CALLS"
  : > "$UNITS"
  FAKE_PYTHON_VERSION=3.12
  # health checks: no waiting, two attempts
  HEALTH_INTERVAL=0
  HEALTH_ATTEMPTS=2
  export CALLS UNITS FAKE_PYTHON_VERSION HEALTH_INTERVAL HEALTH_ATTEMPTS

  # The fakes start with "#!/usr/bin/env bash": the bats image of the pipeline
  # (bats/bats, Alpine) has bash in /usr/local/bin and no /bin/bash.

  # systemctl: list-unit-files prints the units in "$UNITS"; stop fails, like
  # the real one, for a unit that is not installed.
  cat > "$FAKE_BIN/systemctl" <<'EOF'
#!/usr/bin/env bash
echo "systemctl $*" >> "$CALLS"
case "$1" in
  list-unit-files)
    echo "UNIT FILE                        STATE   PRESET"
    while read -r unit; do
      [ -n "$unit" ] && printf '%-32s enabled enabled\n' "$unit"
    done < "$UNITS"
    ;;
  stop)
    grep -qx "$2.service" "$UNITS" || { echo "Unit $2.service not loaded." >&2; exit 5; }
    ;;
esac
exit 0
EOF

  cat > "$FAKE_BIN/sudo" <<'EOF'
#!/usr/bin/env bash
echo "sudo $*" >> "$CALLS"
exec "$@"
EOF

  # python3 -c ...: prints the fake version; -m venv: the activate script
  cat > "$FAKE_BIN/python3" <<'EOF'
#!/usr/bin/env bash
echo "python3 $*" >> "$CALLS"
case "$1" in
  -c) echo "$FAKE_PYTHON_VERSION" ;;
  -m) [ "$2" = venv ] && mkdir -p "$3/bin" && : > "$3/bin/activate" ;;
esac
EOF

  cat > "$FAKE_BIN/pip" <<'EOF'
#!/usr/bin/env bash
echo "pip $*" >> "$CALLS"
EOF

  # curl: succeeds unless FAKE_CURL_FAIL=1 (service not answering)
  cat > "$FAKE_BIN/curl" <<'EOF'
#!/usr/bin/env bash
echo "curl $*" >> "$CALLS"
[ "${FAKE_CURL_FAIL:-0}" != 1 ]
EOF

  # nginx -t: exit status FAKE_NGINX_TEST_STATUS (0 = valid configuration)
  cat > "$FAKE_BIN/nginx" <<'EOF'
#!/usr/bin/env bash
echo "nginx $*" >> "$CALLS"
exit "${FAKE_NGINX_TEST_STATUS:-0}"
EOF

  # ssh, rsync, psql: only logged (ssh prints FAKE_SSH_OUTPUT, psql
  # FAKE_PSQL_OUTPUT); FAKE_SSH_RUN and FAKE_RSYNC_COPY make them act
  cat > "$FAKE_BIN/ssh" <<'EOF'
#!/usr/bin/env bash
echo "ssh $*" >> "$CALLS"
printf '%b' "${FAKE_SSH_OUTPUT:-}"
# FAKE_SSH_RUN=1: the remote command runs here (its paths are the test's own)
if [ "${FAKE_SSH_RUN:-0}" = 1 ]; then bash -c "$2"; fi
EOF
  cat > "$FAKE_BIN/rsync" <<'EOF'
#!/usr/bin/env bash
echo "rsync $*" >> "$CALLS"
# FAKE_RSYNC_COPY=1: copies the source to the destination ("host:" removed)
# with mode 600, as --chmod=F600 does
if [ "${FAKE_RSYNC_COPY:-0}" = 1 ]; then
  src=${*: -2:1}
  dest=${*: -1}
  cp "$src" "${dest#*:}"
  chmod 600 "${dest#*:}"
fi
EOF
  cat > "$FAKE_BIN/psql" <<'EOF'
#!/usr/bin/env bash
echo "psql $* PGPASSWORD=${PGPASSWORD:-}" >> "$CALLS"
printf '%b' "${FAKE_PSQL_OUTPUT:-}"
EOF

  # pg_dump -f FILE: writes a small file, unless FAKE_PG_DUMP_FAIL=1.
  # pg_restore --list: fails with FAKE_PG_RESTORE_FAIL=1.
  cat > "$FAKE_BIN/pg_dump" <<'EOF'
#!/usr/bin/env bash
echo "pg_dump $* PGPASSWORD=${PGPASSWORD:-}" >> "$CALLS"
[ "${FAKE_PG_DUMP_FAIL:-0}" != 1 ] || { echo "pg_dump: error: connection failed" >&2; exit 1; }
while [ "$#" -gt 0 ]; do
  [ "$1" = -f ] && echo "FAKE DUMP" > "$2"
  shift
done
exit 0
EOF
  cat > "$FAKE_BIN/pg_restore" <<'EOF'
#!/usr/bin/env bash
echo "pg_restore $*" >> "$CALLS"
[ "${FAKE_PG_RESTORE_FAIL:-0}" != 1 ]
EOF

  chmod +x "$FAKE_BIN"/*
  export PATH="$FAKE_BIN:$PATH"
}

setup() { common_setup; }

# run_nginx "$NGINX_PRODUCTION": tools folder as on the server, the React
# build already copied (unless NO_BUILD=1), then deploy-nginx.sh.
run_nginx() {
  local site frontend port app api proxy
  read -r site frontend port app api proxy <<< "$1"
  NGINX_TOOLS="$ROOT$(dirname "$frontend")/deploy/nginx"
  NGINX_FILE="$ROOT/etc/nginx/sites-enabled/$site.conf"
  FRONTEND_DIR="$ROOT$frontend"
  mkdir -p "$NGINX_TOOLS" "$FRONTEND_DIR" "$(dirname "$NGINX_FILE")"
  [ "${NO_BUILD:-0}" = 1 ] || echo "<html></html>" > "$FRONTEND_DIR/index.html"
  cp "$CICD_DIR/deploy-nginx.sh" "$CICD_DIR/deploy-lib.sh" "$NGINX_TOOLS/"
  cp -r "$CICD_DIR/nginx" "$NGINX_TOOLS/"
  export NGINX_CONF="$NGINX_FILE"
  run bash "$NGINX_TOOLS/deploy-nginx.sh" "$site" "$FRONTEND_DIR" "$port" "$app" "$api" "$proxy"
}

installed_units() {
  local unit
  for unit in "$@"; do echo "$unit.service" >> "$UNITS"; done
}

# use_env "$ENV_BACKEND": sets COMPONENT SERVICE DEPLOY PORT SUSER, plus
# DIR (deploy folder), TOOLS (tools folder) and UNIT (installed unit) inside
# $ROOT, and creates the folders.
use_env() {
  read -r COMPONENT SERVICE DEPLOY PORT SUSER <<< "$1"
  DIR="$ROOT$DEPLOY"
  TOOLS="$ROOT$(dirname "$DEPLOY")/deploy/$COMPONENT"
  UNIT="$ROOT/etc/systemd/system/$SERVICE.service"
  mkdir -p "$DIR" "$TOOLS"
}

# What the pipeline does before running the script: copy the tools.
copy_tools() {
  cp "$CICD_DIR/deploy-$COMPONENT.sh" "$CICD_DIR/deploy-lib.sh" "$TOOLS/"
  cp -r "$CICD_DIR/systemd" "$TOOLS/"
}

# run_env "$ENV_...": copies the tools and runs the deploy script as the
# pipeline does (bash <tools>/deploy-<component>.sh <service> <folder> <port> <user>).
run_env() {
  use_env "$1"
  copy_tools
  export SERVICE_FILE="$UNIT"
  run bash "$TOOLS/deploy-$COMPONENT.sh" "$SERVICE" "$DIR" "$PORT" "$SUSER"
}

# A previous deploy already happened: the unit is installed (and serve too,
# for the frontend). Clears the call log.
deploy_once() {
  run_env "$1"
  assert_success
  installed_units "$SERVICE"
  : > "$CALLS"
}

calls_log() {
  sed "s|$ROOT||g" "$CALLS"
}

# shellcheck disable=SC2154  # status and output are set by bats' run
assert_success() {
  if [ "$status" -ne 0 ]; then
    echo "exit status $status, output:"
    echo "$output"
    return 1
  fi
}

called() {
  calls_log | grep -qxF "$1"
}

# `! called ...` would not fail a bats test (set -e ignores negated commands)
not_called() {
  if calls_log | grep -qxF "$1"; then
    echo "unexpected call: $1"
    return 1
  fi
}

# Golden files in fixtures/: commands run and unit installed, with real
# server paths. For an intended change, regenerate them with
#   UPDATE_FIXTURES=1 npx --yes bats@1.11.0 cicd/tests
# and review the diff with git before committing.
assert_matches_fixture() { # <fixture> <actual file>
  local fixture="$BATS_TEST_DIRNAME/fixtures/$1"
  if [ "${UPDATE_FIXTURES:-}" = 1 ]; then
    cp "$2" "$fixture"
  fi
  diff -u "$fixture" "$2"
}

assert_calls_match() { # <fixture>
  calls_log > "$BATS_TEST_TMPDIR/calls.actual"
  assert_matches_fixture "$1" "$BATS_TEST_TMPDIR/calls.actual"
}

assert_unit_matches() { # <fixture>
  sed "s|$ROOT||g" "$UNIT" > "$BATS_TEST_TMPDIR/unit.actual"
  assert_matches_fixture "$1" "$BATS_TEST_TMPDIR/unit.actual"
}
