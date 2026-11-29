#!/usr/bin/env bats
# Deploy script cicd/deploy-backend.sh (F8-01 ... F8-04).

load test_helper

with_env_file() { # <env>: the .env the pipeline copies with the backend
  use_env "$1"
  touch "$DIR/.env"
}

# --- Commands and unit (golden files, F8-03/F8-04) ------------------------
# "fresh": first deploy on an empty server. "update": every later deploy.

fresh() { # <env> <service>
  with_env_file "$1"
  run_env "$1"
  assert_success
  assert_calls_match "$2.fresh.calls"
  assert_unit_matches "$2.service"
}

update() { # <env> <service>
  with_env_file "$1"
  deploy_once "$1"
  echo "unit edited by hand" > "$UNIT"
  run_env "$1"
  assert_success
  assert_calls_match "$2.update.calls"
  # the unit is rewritten at every deploy (F8-04): no more stale units
  assert_unit_matches "$2.service"
}

@test "backend: first deploy" { fresh  "$ENV_BACKEND" boardgame; }
@test "backend: update"       { update "$ENV_BACKEND" boardgame; }

# --- systemd units (F8-04) ----------------------------------------------------

@test "units wait for the network and are hardened" {
  local template
  for template in "$CICD_DIR"/systemd/*.service; do
    grep -qxF "After=network-online.target" "$template"
    grep -qxF "Wants=network-online.target" "$template"
    grep -qxF "RestartSec=5" "$template"
    grep -qxF "NoNewPrivileges=yes" "$template"
    grep -qxF "PrivateTmp=yes" "$template"
    grep -qxF "ProtectSystem=full" "$template"
  done
}

# --- Python on the server (F8-04) -----------------------------------------------

@test "backend: a server Python other than 3.12 stops the deploy and leaves the service running" {
  with_env_file "$ENV_BACKEND"
  deploy_once "$ENV_BACKEND"
  export FAKE_PYTHON_VERSION=3.11

  run_env "$ENV_BACKEND"

  [ "$status" -ne 0 ]
  [[ "$output" == *"python3 sul server è 3.11, serve 3.12"* ]]
  not_called "systemctl stop boardgame"
  not_called "pip install -r requirements.txt"
}

# --- sudo: exactly the commands allowed by cicd/sudoers (F8-04, F9-03) ---------

@test "sudo commands of the production deploys are exactly those in cicd/sudoers/boardgame-hub" {
  local used="$BATS_TEST_TMPDIR/sudo.used"
  to_sudoers() {
    calls_log | sed -n \
      -e 's|^sudo systemctl |/usr/bin/systemctl |p' \
      -e 's|^sudo install |/usr/bin/install |p' \
      -e 's|^sudo nginx |/usr/sbin/nginx |p' >> "$used"
    : > "$CALLS"
  }

  # backend: an update runs every sudo command of a first deploy, plus the stop
  with_env_file "$ENV_BACKEND"
  deploy_once "$ENV_BACKEND"
  export BIND_HOST=127.0.0.1
  run_env "$ENV_BACKEND"
  unset BIND_HOST
  assert_success
  to_sudoers

  # nginx: a good deploy, then one whose configuration fails nginx -t
  # (restore of the previous one)
  run_nginx "$NGINX_PRODUCTION"
  assert_success
  to_sudoers
  export FAKE_NGINX_TEST_STATUS=1
  run_nginx "$NGINX_PRODUCTION"
  unset FAKE_NGINX_TEST_STATUS
  [ "$status" -ne 0 ]
  to_sudoers

  sort -u -o "$used" "$used"
  sed -n 's|^ *\(/usr/[^,\\]*[^ ,\\]\)[ ,\\]*$|\1|p' "$CICD_DIR/sudoers/boardgame-hub" | sort -u > "$BATS_TEST_TMPDIR/sudo.allowed"

  diff -u "$BATS_TEST_TMPDIR/sudo.allowed" "$used"
}

# --- The tests themselves run in the bats image of the pipeline ----------------

@test "fake commands do not need /bin/bash (missing in the bats image)" {
  if grep -n '^#!/bin/bash' "$CICD_DIR/tests/test_helper.bash"; then return 1; fi
}

# --- Arguments ---------------------------------------------------------------------

@test "missing arguments stop before touching anything" {
  use_env "$ENV_BACKEND"
  copy_tools

  run bash "$TOOLS/deploy-backend.sh" boardgame "$DIR" 8001
  [ "$status" -eq 2 ]
  [[ "$output" == *"uso: deploy-backend.sh"* ]]

  run bash "$TOOLS/deploy-backend.sh"
  [ "$status" -eq 2 ]

  [ ! -s "$CALLS" ]
}

@test "values that would break the unit file are refused" {
  with_env_file "$ENV_BACKEND"
  copy_tools

  run bash "$TOOLS/deploy-backend.sh" "boardgame x" "$DIR" 8001 boardgame
  [ "$status" -eq 2 ]
  run bash "$TOOLS/deploy-backend.sh" boardgame "relative/path" 8001 boardgame
  [ "$status" -eq 2 ]
  run bash "$TOOLS/deploy-backend.sh" boardgame "$DIR" 80a1 boardgame
  [ "$status" -eq 2 ]
  run bash "$TOOLS/deploy-backend.sh" boardgame "$DIR" 8001 'boardgame;id'
  [ "$status" -eq 2 ]
  [ ! -s "$CALLS" ]
}

# --- "does the service exist?" matches the full unit name (F8-01) ----------------

@test "backend: other boardgame-* units do not count as the backend" {
  installed_units boardgame-test boardgame-other
  with_env_file "$ENV_BACKEND"

  run_env "$ENV_BACKEND"

  assert_success
  not_called "systemctl stop boardgame"
  called "systemctl restart boardgame"
}

# --- .env readable only by its owner (F8-01) -----------------------------------------

@test "backend: .env ends up with mode 600" {
  [[ "$OSTYPE" == msys* || "$OSTYPE" == cygwin* ]] && skip "NTFS has no Unix permissions"
  with_env_file "$ENV_BACKEND"
  chmod 644 "$DIR/.env"

  run_env "$ENV_BACKEND"

  assert_success
  [ "$(stat -c %a "$DIR/.env")" = "600" ]
}

@test "backend: a missing .env stops the deploy and leaves the service running" {
  installed_units boardgame
  run_env "$ENV_BACKEND"

  [ "$status" -ne 0 ]
  not_called "systemctl stop boardgame"
  not_called "systemctl restart boardgame"
}
