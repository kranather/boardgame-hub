# Shared setup for the deploy-script tests.
#
# The scripts run for real, from a tools folder laid out as on the server,
# inside a fake filesystem root ($ROOT). systemctl, sudo, python3, pip and
# npm are fakes put first in PATH: no server, no root, no network. Every fake
# call is appended to "$CALLS"; calls_log prints it with $ROOT stripped, so
# the paths are the real server paths.

# shellcheck disable=SC2034  # ENV_* and the helpers are used by the .bats files
CICD_DIR="$(cd "$BATS_TEST_DIRNAME/.." && pwd)"
REPO_DIR="$(cd "$CICD_DIR/.." && pwd)"

# The four environments of deploy-backend.sh / deploy-frontend.sh:
# component, service, folder, port, user.
ENV_TESTING_BACKEND="backend boardgame /opt/boardgame-hub/backend 8001 boardgame"
ENV_COLL_BACKEND="backend boardgame-coll /opt/boardgame-hub-coll/backend 8002 boardgame-coll"
ENV_TESTING_FRONTEND="frontend boardgame-frontend /opt/boardgame-hub/frontend 3000 boardgame"
ENV_COLL_FRONTEND="frontend boardgame-coll-frontend /opt/boardgame-hub-coll/frontend 3001 boardgame-coll"

# deploy-nginx.sh in production (CT 170): site, frontend folder, backend
# port, app host, API host.
NGINX_PRODUCTION="boardgame-hub /opt/boardgame-hub/frontend 8001 boardgamehub.kranather.eu api.kranather.eu"

setup() {
  # The bats step of the pipeline gets the variables of the manual run
  # (DEPLOY_ANY_BRANCH=yes) and those of the CI: a test sees only what it
  # sets, wherever it runs.
  unset DEPLOY_ANY_BRANCH DEPLOY_HOST CI_COMMIT_BRANCH CI_COMMIT_SHA DRONE_BRANCH \
    APP_VERSION BIND_HOST NGINX_CONF SERVICE_FILE LOG_LEVEL SEQ_URL SEQ_API_KEY \
    SEQ_MIN_LEVEL TOKEN_EXPIRY_HOURS HAVEIBEENPWNED_URL \
    DEADLINE_SCHEDULER_DISABLED DEADLINE_SCHEDULER_INTERVAL_SECONDS \
    REACT_APP_IMPORT_POLL_INTERVAL_MS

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

  # The fakes start with "#!/usr/bin/env bash": the bats image used by Drone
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

  # npm install --prefix DIR ...: the serve executable in DIR
  cat > "$FAKE_BIN/npm" <<'EOF'
#!/usr/bin/env bash
echo "npm $*" >> "$CALLS"
if [ "$1 $2" = "install --prefix" ]; then
  mkdir -p "$3/node_modules/.bin"
  printf '#!/bin/sh\n' > "$3/node_modules/.bin/serve"
  chmod +x "$3/node_modules/.bin/serve"
fi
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

  # ssh, rsync, psql: only logged (psql prints FAKE_PSQL_OUTPUT)
  cat > "$FAKE_BIN/ssh" <<'EOF'
#!/usr/bin/env bash
echo "ssh $*" >> "$CALLS"
EOF
  cat > "$FAKE_BIN/rsync" <<'EOF'
#!/usr/bin/env bash
echo "rsync $*" >> "$CALLS"
EOF
  cat > "$FAKE_BIN/psql" <<'EOF'
#!/usr/bin/env bash
echo "psql $* PGPASSWORD=${PGPASSWORD:-}" >> "$CALLS"
printf '%b' "${FAKE_PSQL_OUTPUT:-}"
EOF

  chmod +x "$FAKE_BIN"/*
  export PATH="$FAKE_BIN:$PATH"
}

# run_nginx "$NGINX_PRODUCTION": tools folder as on the server, the React
# build already copied (unless NO_BUILD=1), then deploy-nginx.sh.
run_nginx() {
  local site frontend port app api
  read -r site frontend port app api <<< "$1"
  NGINX_TOOLS="$ROOT/opt/boardgame-hub/deploy/nginx"
  NGINX_FILE="$ROOT/etc/nginx/sites-enabled/$site.conf"
  FRONTEND_DIR="$ROOT$frontend"
  mkdir -p "$NGINX_TOOLS" "$FRONTEND_DIR" "$(dirname "$NGINX_FILE")"
  [ "${NO_BUILD:-0}" = 1 ] || echo "<html></html>" > "$FRONTEND_DIR/index.html"
  cp "$CICD_DIR/deploy-nginx.sh" "$CICD_DIR/deploy-lib.sh" "$NGINX_TOOLS/"
  cp -r "$CICD_DIR/nginx" "$NGINX_TOOLS/"
  export NGINX_CONF="$NGINX_FILE"
  run bash "$NGINX_TOOLS/deploy-nginx.sh" "$site" "$FRONTEND_DIR" "$port" "$app" "$api"
}

installed_units() {
  local unit
  for unit in "$@"; do echo "$unit.service" >> "$UNITS"; done
}

# use_env "$ENV_COLL_BACKEND": sets COMPONENT SERVICE DEPLOY PORT SUSER, plus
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
