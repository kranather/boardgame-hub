#!/usr/bin/env bats
# Deploy scripts in cicd/ (F8-01, F8-02).

load test_helper

# --- "does the service exist?" matches the full unit name (F8-01) ----------
# The old check, grep "^${SERVICE_NAME}", also matched boardgame-frontend and
# boardgame-coll: on a VM without the unit, systemctl stop failed and set -e
# aborted the deploy.

@test "backend-cd.sh: other boardgame-* units do not count as the backend" {
  installed_units boardgame-frontend boardgame-coll
  touch "$WORK/.env"

  run_deploy backend-cd.sh

  assert_success
  not_called "systemctl stop boardgame"
  called "systemctl start boardgame"
}

@test "backend-cd_testing.sh: boardgame-coll-frontend does not count as boardgame-coll" {
  installed_units boardgame-coll-frontend
  touch "$WORK/.env"

  run_deploy backend-cd_testing.sh

  assert_success
  not_called "systemctl stop boardgame-coll"
}

@test "frontend.sh: a boardgame-frontend-old unit does not count as boardgame-frontend" {
  installed_units boardgame boardgame-frontend-old

  run_deploy frontend.sh

  assert_success
  not_called "systemctl stop boardgame-frontend"
}

@test "frontend_testing.sh: boardgame-coll-frontend-old does not count as boardgame-coll-frontend" {
  installed_units boardgame-coll boardgame-coll-frontend-old

  run_deploy frontend_testing.sh

  assert_success
  not_called "systemctl stop boardgame-coll-frontend"
}

@test "backend-cd.sh: an installed backend is stopped before the deploy" {
  installed_units boardgame boardgame-frontend
  touch "$WORK/.env"

  run_deploy backend-cd.sh

  assert_success
  called "systemctl stop boardgame"
  called "systemctl start boardgame"
}

@test "frontend.sh: an installed frontend is stopped before the deploy" {
  installed_units boardgame boardgame-frontend

  run_deploy frontend.sh

  assert_success
  called "systemctl stop boardgame-frontend"
}

# --- .env readable only by its owner (F8-01) --------------------------------

@test "backend-cd.sh: .env ends up with mode 600" {
  [[ "$OSTYPE" == msys* || "$OSTYPE" == cygwin* ]] && skip "NTFS has no Unix permissions"
  touch "$WORK/.env"
  chmod 644 "$WORK/.env"

  run_deploy backend-cd.sh

  assert_success
  [ "$(stat -c %a "$WORK/.env")" = "600" ]
}

@test "backend-cd_testing.sh: .env ends up with mode 600" {
  [[ "$OSTYPE" == msys* || "$OSTYPE" == cygwin* ]] && skip "NTFS has no Unix permissions"
  touch "$WORK/.env"
  chmod 644 "$WORK/.env"

  run_deploy backend-cd_testing.sh

  assert_success
  [ "$(stat -c %a "$WORK/.env")" = "600" ]
}

@test "backend-cd.sh: the deploy stops if .env is missing" {
  run_deploy backend-cd.sh

  [ "$status" -ne 0 ]
  not_called "systemctl start boardgame"
}

# --- systemd unit ---------------------------------------------------------

@test "backend-cd.sh: creates the unit when it is missing" {
  touch "$WORK/.env"

  run_deploy backend-cd.sh

  assert_success
  grep -qxF "ExecStart=$WORK/venv/bin/uvicorn server:app --host 0.0.0.0 --port 8001" "$WORK/unit.service"
  grep -qxF "User=boardgame" "$WORK/unit.service"
  called "systemctl daemon-reload"
  called "pip install -r requirements.txt"
}

@test "frontend.sh: creates the unit when it is missing" {
  run_deploy frontend.sh

  assert_success
  grep -qxF "ExecStart=/usr/bin/npx serve -s . -l 3000" "$WORK/unit.service"
  called "systemctl daemon-reload"
  called "systemctl enable boardgame-frontend"
}

@test "frontend.sh: an existing unit is left untouched" {
  echo "custom unit" > "$WORK/unit.service"

  run_deploy frontend.sh

  assert_success
  [ "$(cat "$WORK/unit.service")" = "custom unit" ]
  not_called "systemctl daemon-reload"
}
