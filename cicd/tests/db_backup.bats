#!/usr/bin/env bats
# Backup of the database before the migrations (F8-07): db-backup.sh makes
# the dump, db-backup-store.sh copies it to CT 170 and keeps the last five.
# shellcheck disable=SC2030,SC2031
# (each @test is its own subshell: the exports stay local to it)

load test_helper

# A copy of the CI scripts, a known_hosts for the deploy server and HOME in
# the test folder. Sets REPO.
backup_repo() {
  REPO="$BATS_TEST_TMPDIR/repo"
  mkdir -p "$REPO/cicd"
  cp -r "$CICD_DIR/ci" "$REPO/cicd/"
  echo "192.168.1.170 ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAItestkey" > "$REPO/cicd/known_hosts"
  export HOME="$BATS_TEST_TMPDIR/home"
  mkdir -p "$HOME"
}

dump_env() {
  export DB_HOST=192.168.1.106 DB_PORT=5432 DB_NAME=boardgame_hub
  export DB_MIGRATIONS_USER=boardgame_hub_migrations DB_MIGRATIONS_PASSWORD='p@ss:w/rd#?%'
  export CI_COMMIT_SHA=abc1234def5678
}

store_env() {
  # a "server" inside the test folder: the ssh and rsync fakes act on it
  SERVER="$BATS_TEST_TMPDIR/server/opt/boardgame-hub"
  mkdir -p "$SERVER"
  export DEPLOY_HOST=192.168.1.170 DEPLOY_USER=boardgame DEPLOY_ROOT="$SERVER" SSH_KEY=fake-key
}

is_windows() { [[ "$OSTYPE" == msys* || "$OSTYPE" == cygwin* ]]; }

make_dump() { # <name>: a dump in db-backup/, as db-backup.sh leaves it
  mkdir -p "$REPO/db-backup"
  echo "FAKE DUMP" > "$REPO/db-backup/$1"
}

# --- db-backup.sh -------------------------------------------------------------------

@test "backup: pg_dump -Fc over the network as the migrations role, then a check of the archive" {
  backup_repo; dump_env

  run bash "$REPO/cicd/ci/db-backup.sh"

  assert_success
  calls_log | grep -qE "^pg_dump -Fc --no-password -h 192\.168\.1\.106 -p 5432 -U boardgame_hub_migrations -d boardgame_hub -f .*/db-backup/boardgame_hub-[0-9]{8}T[0-9]{6}Z-abc1234\.dump\.partial PGPASSWORD=p@ss:w/rd#\?%$"
  calls_log | grep -q "^pg_restore --list "
}

@test "backup: one dump named with date and commit, no leftovers, private" {
  backup_repo; dump_env

  run bash "$REPO/cicd/ci/db-backup.sh"

  assert_success
  local files=("$REPO"/db-backup/*)
  [ "${#files[@]}" -eq 1 ]
  [[ "${files[0]}" =~ /boardgame_hub-[0-9]{8}T[0-9]{6}Z-abc1234\.dump$ ]]
  if ! is_windows; then
    [ "$(stat -c %a "${files[0]}")" = "600" ]
    [ "$(stat -c %a "$REPO/db-backup")" = "700" ]
  fi
}

@test "backup: a failing pg_dump stops the step and leaves no dump" {
  backup_repo; dump_env
  export FAKE_PG_DUMP_FAIL=1

  run bash "$REPO/cicd/ci/db-backup.sh"

  [ "$status" -ne 0 ]
  [ -z "$(ls -A "$REPO/db-backup")" ]
}

@test "backup: a dump that pg_restore cannot list stops the step" {
  backup_repo; dump_env
  export FAKE_PG_RESTORE_FAIL=1

  run bash "$REPO/cicd/ci/db-backup.sh"

  [ "$status" -ne 0 ]
  [[ "$output" == *"vuoto o non leggibile"* ]]
  [ -z "$(ls -A "$REPO/db-backup")" ]
}

@test "backup: a missing password is an error before any connection" {
  backup_repo; dump_env
  unset DB_MIGRATIONS_PASSWORD

  run bash "$REPO/cicd/ci/db-backup.sh"

  [ "$status" -ne 0 ]
  [ ! -s "$CALLS" ]
}

# --- db-backup-store.sh -----------------------------------------------------------------

@test "store: copies the dump to the server, private, and keeps the last five" {
  backup_repo; store_env
  export FAKE_SSH_RUN=1 FAKE_RSYNC_COPY=1
  # six dumps already there, plus a file that is not ours
  mkdir -p "$SERVER/backups"
  local day
  for day in 20261101 20261102 20261103 20261104 20261105 20261106; do
    echo old > "$SERVER/backups/boardgame_hub-${day}T030000Z-1111111.dump"
  done
  echo keep-me > "$SERVER/backups/notes.txt"
  make_dump "boardgame_hub-20261129T100000Z-abc1234.dump"

  run bash "$REPO/cicd/ci/db-backup-store.sh"

  assert_success
  local kept
  # shellcheck disable=SC2012  # file names made by the test, all plain
  kept=$(cd "$SERVER/backups" && ls -1 | tr '\n' ' ')
  [ "$kept" = "boardgame_hub-20261103T030000Z-1111111.dump boardgame_hub-20261104T030000Z-1111111.dump boardgame_hub-20261105T030000Z-1111111.dump boardgame_hub-20261106T030000Z-1111111.dump boardgame_hub-20261129T100000Z-abc1234.dump notes.txt " ]
  if ! is_windows; then  # NTFS has no Unix permissions
    [ "$(stat -c %a "$SERVER/backups")" = "700" ]
    [ "$(stat -c %a "$SERVER/backups/boardgame_hub-20261129T100000Z-abc1234.dump")" = "600" ]
  fi
  # the dump of the workspace does not stay around
  [ ! -e "$REPO/db-backup" ]
}

@test "store: BACKUP_KEEP changes how many dumps stay" {
  backup_repo; store_env
  export FAKE_SSH_RUN=1 FAKE_RSYNC_COPY=1 BACKUP_KEEP=2
  mkdir -p "$SERVER/backups"
  echo old > "$SERVER/backups/boardgame_hub-20261101T030000Z-1111111.dump"
  echo old > "$SERVER/backups/boardgame_hub-20261102T030000Z-1111111.dump"
  make_dump "boardgame_hub-20261129T100000Z-abc1234.dump"

  run bash "$REPO/cicd/ci/db-backup-store.sh"

  assert_success
  # shellcheck disable=SC2012  # file names made by the test, all plain
  [ "$(ls -1 "$SERVER/backups" | wc -l)" -eq 2 ]
  [ -e "$SERVER/backups/boardgame_hub-20261129T100000Z-abc1234.dump" ]
  [ -e "$SERVER/backups/boardgame_hub-20261102T030000Z-1111111.dump" ]
}

@test "store: a copy that does not match the original stops the step before deleting anything" {
  backup_repo; store_env
  export FAKE_SSH_OUTPUT='0000000000000000000000000000000000000000000000000000000000000000  /x\n'
  make_dump "boardgame_hub-20261129T100000Z-abc1234.dump"

  run bash "$REPO/cicd/ci/db-backup-store.sh"

  [ "$status" -ne 0 ]
  [[ "$output" == *"non coincide"* ]]
  if calls_log | grep -q "xargs"; then echo "old dumps deleted after a bad copy"; return 1; fi
}

@test "store: without exactly one dump nothing is sent" {
  backup_repo; store_env

  run bash "$REPO/cicd/ci/db-backup-store.sh"
  [ "$status" -ne 0 ]

  make_dump "boardgame_hub-20261129T100000Z-aaaaaaa.dump"
  make_dump "boardgame_hub-20261129T100001Z-bbbbbbb.dump"
  run bash "$REPO/cicd/ci/db-backup-store.sh"
  [ "$status" -ne 0 ]
  [ ! -s "$CALLS" ]
}

@test "store: a server missing from known_hosts gets no connection" {
  backup_repo; store_env
  export DEPLOY_HOST=192.168.1.171
  make_dump "boardgame_hub-20261129T100000Z-abc1234.dump"

  run bash "$REPO/cicd/ci/db-backup-store.sh"

  [ "$status" -ne 0 ]
  [ ! -s "$CALLS" ]
}

@test "store: BACKUP_KEEP must be a positive number" {
  backup_repo; store_env
  export BACKUP_KEEP=0
  make_dump "boardgame_hub-20261129T100000Z-abc1234.dump"

  run bash "$REPO/cicd/ci/db-backup-store.sh"

  [ "$status" -eq 2 ]
  [ ! -s "$CALLS" ]
}

# --- pipeline ---------------------------------------------------------------------------

@test "woodpecker: the backup runs before the migration, with postgres:15 and the existing secrets" {
  local file="$REPO_DIR/.woodpecker/production.yaml"
  local backup store migrate
  backup=$(grep -n '^  - name: db-backup$' "$file" | cut -d: -f1)
  store=$(grep -n '^  - name: db-backup-store$' "$file" | cut -d: -f1)
  migrate=$(grep -n '^  - name: migrate$' "$file" | cut -d: -f1)
  [ -n "$backup" ] && [ "$backup" -lt "$store" ] && [ "$store" -lt "$migrate" ]
  sed -n "$((backup + 1)),$((store - 1))p" "$file" | grep -qx "    image: postgres:15"
  sed -n "$((backup + 1)),$((store - 1))p" "$file" | grep -qx "        from_secret: POSTGRES_DB_MIGRATIONS_PASSWORD"
  sed -n "$((store + 1)),$((migrate - 1))p" "$file" | grep -qx "        from_secret: SSH_KEY_DEPLOY"
}

@test "the dumps of the workspace are never committed" {
  sed 's/[[:cntrl:]]*$//' "$REPO_DIR/.gitignore" | grep -qx "db-backup/"
}
