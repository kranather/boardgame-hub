#!/usr/bin/env bats
# Deploy scripts cicd/deploy-backend.sh and cicd/deploy-frontend.sh
# (F8-01, F8-02, F8-03).

load test_helper

# --- Same commands and same unit as the four scripts they replaced (F8-03) --
# "fresh": first deploy, nothing installed. "update": unit installed.

fresh() { # <env> <service>
  touch "$WORK/.env"
  run_env "$1"
  assert_success
  assert_calls_match "$2.fresh.calls"
  assert_unit_matches "$2.service"
}

update() { # <env> <service>
  touch "$WORK/.env"
  installed_units "$2"
  echo "existing unit" > "$WORK/unit.service"
  run_env "$1"
  assert_success
  assert_calls_match "$2.update.calls"
  [ "$(cat "$WORK/unit.service")" = "existing unit" ]
}

@test "testing backend: first deploy as before"   { fresh  "$ENV_TESTING_BACKEND"  boardgame; }
@test "testing backend: update as before"         { update "$ENV_TESTING_BACKEND"  boardgame; }
@test "coll backend: first deploy as before"      { fresh  "$ENV_COLL_BACKEND"     boardgame-coll; }
@test "coll backend: update as before"            { update "$ENV_COLL_BACKEND"     boardgame-coll; }
@test "testing frontend: first deploy as before"  { fresh  "$ENV_TESTING_FRONTEND" boardgame-frontend; }
@test "testing frontend: update as before"        { update "$ENV_TESTING_FRONTEND" boardgame-frontend; }
@test "coll frontend: first deploy as before"     { fresh  "$ENV_COLL_FRONTEND"    boardgame-coll-frontend; }
@test "coll frontend: update as before"           { update "$ENV_COLL_FRONTEND"    boardgame-coll-frontend; }

# --- Where the real environments are deployed --------------------------------

@test ".drone.yml deploys the testing backend with the same values as before" {
  grep -qF '"bash -s" -- boardgame /opt/boardgame-hub/backend 8001 boardgame < cicd/deploy-backend.sh' \
    "$CICD_DIR/../.drone.yml"
}

@test ".drone.yml deploys the testing frontend with the same values as before" {
  grep -qF '"bash -s" -- boardgame-frontend /opt/boardgame-hub/frontend 3000 boardgame < cicd/deploy-frontend.sh' \
    "$CICD_DIR/../.drone.yml"
}

@test "DEPLOYMENT.md has the commands for the coll environment" {
  local doc="$CICD_DIR/../docs/DEPLOYMENT.md"
  grep -qF '"bash -s" -- boardgame-coll /opt/boardgame-hub-coll/backend 8002 boardgame-coll < cicd/deploy-backend.sh' "$doc"
  grep -qF '"bash -s" -- boardgame-coll-frontend /opt/boardgame-hub-coll/frontend 3001 boardgame-coll < cicd/deploy-frontend.sh' "$doc"
}

# --- Arguments -----------------------------------------------------------------

@test "deploy-backend.sh: missing arguments stop before touching anything" {
  run bash "$CICD_DIR/deploy-backend.sh" boardgame "$WORK" 8001

  [ "$status" -eq 2 ]
  [[ "$output" == *"uso: deploy-backend.sh"* ]]
  [ ! -s "$CALLS" ]
}

@test "deploy-frontend.sh: missing arguments stop before touching anything" {
  run bash "$CICD_DIR/deploy-frontend.sh"

  [ "$status" -eq 2 ]
  [ ! -s "$CALLS" ]
}

@test "deploy scripts: values that would break the unit file are refused" {
  touch "$WORK/.env"

  run bash "$CICD_DIR/deploy-backend.sh" "boardgame x" "$WORK" 8001 boardgame
  [ "$status" -eq 2 ]
  run bash "$CICD_DIR/deploy-backend.sh" boardgame "relative/path" 8001 boardgame
  [ "$status" -eq 2 ]
  run bash "$CICD_DIR/deploy-frontend.sh" boardgame-frontend "$WORK" 30a0 boardgame
  [ "$status" -eq 2 ]
  run bash "$CICD_DIR/deploy-frontend.sh" boardgame-frontend "$WORK" 3000 'boardgame;id'
  [ "$status" -eq 2 ]
  [ ! -s "$CALLS" ]
}

# --- "does the service exist?" matches the full unit name (F8-01) ------------
# The old check, grep "^${SERVICE_NAME}", also matched boardgame-frontend and
# boardgame-coll: on a VM without the unit, systemctl stop failed and set -e
# aborted the deploy.

@test "testing backend: other boardgame-* units do not count as the backend" {
  installed_units boardgame-frontend boardgame-coll
  touch "$WORK/.env"

  run_env "$ENV_TESTING_BACKEND"

  assert_success
  not_called "systemctl stop boardgame"
  called "systemctl start boardgame"
}

@test "coll backend: boardgame-coll-frontend does not count as boardgame-coll" {
  installed_units boardgame-coll-frontend
  touch "$WORK/.env"

  run_env "$ENV_COLL_BACKEND"

  assert_success
  not_called "systemctl stop boardgame-coll"
}

@test "testing frontend: a boardgame-frontend-old unit does not count as boardgame-frontend" {
  installed_units boardgame boardgame-frontend-old

  run_env "$ENV_TESTING_FRONTEND"

  assert_success
  not_called "systemctl stop boardgame-frontend"
}

@test "coll frontend: boardgame-coll-frontend-old does not count as boardgame-coll-frontend" {
  installed_units boardgame-coll boardgame-coll-frontend-old

  run_env "$ENV_COLL_FRONTEND"

  assert_success
  not_called "systemctl stop boardgame-coll-frontend"
}

# --- .env readable only by its owner (F8-01) ----------------------------------

@test "testing backend: .env ends up with mode 600" {
  [[ "$OSTYPE" == msys* || "$OSTYPE" == cygwin* ]] && skip "NTFS has no Unix permissions"
  touch "$WORK/.env"
  chmod 644 "$WORK/.env"

  run_env "$ENV_TESTING_BACKEND"

  assert_success
  [ "$(stat -c %a "$WORK/.env")" = "600" ]
}

@test "coll backend: .env ends up with mode 600" {
  [[ "$OSTYPE" == msys* || "$OSTYPE" == cygwin* ]] && skip "NTFS has no Unix permissions"
  touch "$WORK/.env"
  chmod 644 "$WORK/.env"

  run_env "$ENV_COLL_BACKEND"

  assert_success
  [ "$(stat -c %a "$WORK/.env")" = "600" ]
}

@test "backend: the deploy stops if .env is missing" {
  run_env "$ENV_TESTING_BACKEND"

  [ "$status" -ne 0 ]
  not_called "systemctl start boardgame"
}
