# Shared setup for the deploy-script tests.
#
# The scripts run for real, but systemctl, sudo, python3 and pip are fakes
# put first in PATH: no server, no root, no network. Every fake call is
# appended to "$CALLS", so a test can check which commands a script ran.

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

# run_deploy <script>: runs cicd/<script> on a temporary deploy folder.
# The unit file goes in the same folder, so "unit missing" is the default.
run_deploy() {
  export DEPLOY_PATH="$WORK"
  export SERVICE_FILE="$WORK/unit.service"
  run bash "$CICD_DIR/$1"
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
