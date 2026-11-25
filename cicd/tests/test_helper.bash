# Shared setup for the deploy-script tests.
#
# The scripts run for real, but systemctl, sudo, python3 and pip are fakes
# put first in PATH: no server, no root, no network. Every fake call is
# appended to "$CALLS", so a test can check which commands a script ran.

# shellcheck disable=SC2034  # ENV_* and the helpers are used by the .bats files
CICD_DIR="$(cd "$BATS_TEST_DIRNAME/.." && pwd)"

setup() {
  WORK="$BATS_TEST_TMPDIR/work"
  FAKE_BIN="$BATS_TEST_TMPDIR/bin"
  CALLS="$BATS_TEST_TMPDIR/calls.log"
  UNITS="$BATS_TEST_TMPDIR/units"
  mkdir -p "$WORK" "$FAKE_BIN"
  : > "$CALLS"
  : > "$UNITS"
  export CALLS UNITS

  # systemctl: list-unit-files prints the units in "$UNITS"; stop fails, like
  # the real one, for a unit that is not installed.
  cat > "$FAKE_BIN/systemctl" <<'EOF'
#!/bin/bash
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
#!/bin/bash
exec "$@"
EOF

  # python3 -m venv venv: just the activate script the deploy sources
  cat > "$FAKE_BIN/python3" <<'EOF'
#!/bin/bash
echo "python3 $*" >> "$CALLS"
if [ "$1 $2" = "-m venv" ]; then mkdir -p "$3/bin" && : > "$3/bin/activate"; fi
EOF

  cat > "$FAKE_BIN/pip" <<'EOF'
#!/bin/bash
echo "pip $*" >> "$CALLS"
EOF

  chmod +x "$FAKE_BIN"/*
  export PATH="$FAKE_BIN:$PATH"
}

# installed_units boardgame-frontend boardgame-coll ...
installed_units() {
  local unit
  for unit in "$@"; do echo "$unit.service" >> "$UNITS"; done
}

# The four environments: script, service, port, user (folders are temporary
# in the tests; the real ones are checked against .drone.yml and the docs).
# Same values as the scripts they replaced (F8-03).
ENV_TESTING_BACKEND="deploy-backend.sh boardgame 8001 boardgame"
ENV_COLL_BACKEND="deploy-backend.sh boardgame-coll 8002 boardgame-coll"
ENV_TESTING_FRONTEND="deploy-frontend.sh boardgame-frontend 3000 boardgame"
ENV_COLL_FRONTEND="deploy-frontend.sh boardgame-coll-frontend 3001 boardgame-coll"

# run_deploy <script> <service> <port> <user>: runs cicd/<script> on a
# temporary deploy folder. The unit file goes in the same folder, so "unit
# missing" is the default.
run_deploy() {
  export SERVICE_FILE="$WORK/unit.service"
  run bash "$CICD_DIR/$1" "$2" "$WORK" "$3" "$4"
}

# run_env "$ENV_COLL_BACKEND"
run_env() {
  # shellcheck disable=SC2086  # the ENV_* strings are word lists on purpose
  run_deploy $1
}

# The golden files in fixtures/ were recorded from the four pre-F8-03 scripts
# (backend-cd.sh, backend-cd_testing.sh, frontend.sh, frontend_testing.sh).
assert_calls_match() { # <fixture>
  diff -u "$BATS_TEST_DIRNAME/fixtures/$1" "$CALLS"
}

assert_unit_matches() { # <fixture>
  diff -u "$BATS_TEST_DIRNAME/fixtures/$1" <(sed "s|$WORK|@DEPLOY_PATH@|g" "$WORK/unit.service")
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
  grep -qxF "$1" "$CALLS"
}

# `! called ...` would not fail a bats test (set -e ignores negated commands)
not_called() {
  if grep -qxF "$1" "$CALLS"; then
    echo "unexpected call: $1"
    return 1
  fi
}
