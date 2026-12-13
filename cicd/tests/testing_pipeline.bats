#!/usr/bin/env bats
# Each @test runs in its own subshell: the exports below are meant to stay
# local to it (SC2030/SC2031). NGINX_FILE is set by run_nginx (SC2153).
# shellcheck disable=SC2030,SC2031,SC2153
# Testing on CT 171 (F9-07): the scripts with the -test names, the sudoers
# file, and .woodpecker/testing.yaml.

load test_helper

YAML="$REPO_DIR/.woodpecker/testing.yaml"

with_env_file() { # <env>: the .env the pipeline copies with the backend
  use_env "$1"
  touch "$DIR/.env"
}

# The environment of the deploy-backend step of testing.yaml (fake secrets)
testing_step_env() {
  export APP_ENVIRONMENT=testing APP_URL=https://boardgamehub-test.lan.kranather.eu
  export API_URL=https://api-test.lan.kranather.eu COOKIE_DOMAIN=.lan.kranather.eu
  export CORS_ORIGINS=https://boardgamehub-test.lan.kranather.eu
  export GOOGLE_REDIRECT_URI=https://api-test.lan.kranather.eu/api/auth/google/callback
  export SEQ_URL=http://192.168.1.169:5341
  export DB_HOST=192.168.1.106 DB_PORT=5432 DB_NAME=boardgame_hub_testing DB_APP_USER=boardgame_hub_app_testing
  export DB_APP_PASSWORD=pw JWT_SECRET=jwt TOKEN_ENCRYPTION_KEY=fernet
  export GOOGLE_CLIENT_ID=gid GOOGLE_CLIENT_SECRET=gsecret BGG_API_TOKEN=bgg SEQ_API_KEY=seq
  export CI_COMMIT_SHA=abc1234
}

# --- scripts with the -test names --------------------------------------------------

@test "testing backend: the service, folders and user take the -test names" {
  with_env_file "$ENV_BACKEND_TEST"
  export BIND_HOST=127.0.0.1
  run_env "$ENV_BACKEND_TEST"

  assert_success
  called "systemctl restart boardgame-test"
  called "sudo install -m 644 /opt/boardgame-hub-test/deploy/backend/boardgame-test.service /etc/systemd/system/boardgame-test.service"
  grep -qxF "ExecStart=/opt/boardgame-hub-test/backend/venv/bin/uvicorn server:app --host 127.0.0.1 --port 8001 --proxy-headers --forwarded-allow-ips 127.0.0.1" <(sed "s|$ROOT||g" "$UNIT")
  grep -qxF "User=boardgame-test" <(sed "s|$ROOT||g" "$UNIT")
}

@test "testing nginx: the site is boardgame-hub-test, with the LAN names" {
  run_nginx "$NGINX_TESTING"

  assert_success
  grep -qF "server_name boardgamehub-test.lan.kranather.eu;" "$NGINX_FILE"
  grep -qF "server_name api-test.lan.kranather.eu;" "$NGINX_FILE"
  grep -qxF "set_real_ip_from 192.168.1.168;" "$NGINX_FILE"
  called "sudo install -m 644 /opt/boardgame-hub-test/deploy/nginx/boardgame-hub-test.conf /etc/nginx/sites-enabled/boardgame-hub-test.conf"
}

@test "testing sudo commands are exactly those in cicd/sudoers/boardgame-hub-test" {
  local used="$BATS_TEST_TMPDIR/sudo.used"
  to_sudoers() {
    calls_log | sed -n \
      -e 's|^sudo systemctl |/usr/bin/systemctl |p' \
      -e 's|^sudo install |/usr/bin/install |p' \
      -e 's|^sudo nginx |/usr/sbin/nginx |p' >> "$used"
    : > "$CALLS"
  }

  with_env_file "$ENV_BACKEND_TEST"
  deploy_once "$ENV_BACKEND_TEST"
  export BIND_HOST=127.0.0.1
  run_env "$ENV_BACKEND_TEST"
  unset BIND_HOST
  assert_success
  to_sudoers

  run_nginx "$NGINX_TESTING"
  assert_success
  to_sudoers
  export FAKE_NGINX_TEST_STATUS=1
  run_nginx "$NGINX_TESTING"
  unset FAKE_NGINX_TEST_STATUS
  [ "$status" -ne 0 ]
  to_sudoers

  sort -u -o "$used" "$used"
  sed -n 's|^ *\(/usr/[^,\\]*[^ ,\\]\)[ ,\\]*$|\1|p' "$CICD_DIR/sudoers/boardgame-hub-test" | sort -u > "$BATS_TEST_TMPDIR/sudo.allowed"

  diff -u "$BATS_TEST_TMPDIR/sudo.allowed" "$used"
}

@test "testing sudoers: only the -test user and the -test names, none of production" {
  local file="$CICD_DIR/sudoers/boardgame-hub-test"
  grep -q '^boardgame-test ALL=(root) NOPASSWD:' "$file"
  if grep -v '^#' "$file" | grep -E '(^|[ /])boardgame( |\.service|$)|/opt/boardgame-hub/|boardgame-hub\.conf'; then
    echo "production names in the testing sudoers"; return 1
  fi
}

# --- the testing backend .env, without email ----------------------------------------

@test "testing .env: no email key is fine, and nothing can be sent" {
  testing_step_env
  run bash "$CICD_DIR/ci/write-backend-env.sh" "$BATS_TEST_TMPDIR/backend.env"

  assert_success
  [[ "$output" == *"nessuna email partirà"* ]]
  local env="$BATS_TEST_TMPDIR/backend.env"
  grep -qxF "ENVIRONMENT='testing'" "$env"
  grep -qxF "EMAIL_API_TOKEN=''" "$env"
  grep -qxF "COOKIE_DOMAIN='.lan.kranather.eu'" "$env"
  grep -qxF "REGISTRATION_ENABLED='false'" "$env"
  grep -q "boardgame_hub_app_testing" "$env"
}

@test "testing .env: an email key given in testing is still written (nobody forbids it)" {
  testing_step_env
  export EMAIL_API_TOKEN=resend SENDER_EMAIL_FROM=noreply@mail.example
  run bash "$CICD_DIR/ci/write-backend-env.sh" "$BATS_TEST_TMPDIR/backend.env"

  assert_success
  grep -qxF "EMAIL_API_TOKEN='resend'" "$BATS_TEST_TMPDIR/backend.env"
}

@test "production .env: without the email key it still stops" {
  testing_step_env
  export APP_ENVIRONMENT=production
  run bash "$CICD_DIR/ci/write-backend-env.sh" "$BATS_TEST_TMPDIR/backend.env"

  [ "$status" -ne 0 ]
  [[ "$output" == *"EMAIL_API_TOKEN è vuota"* ]]
}

@test "testing .env: the other secrets are still required" {
  testing_step_env
  export JWT_SECRET=""
  run bash "$CICD_DIR/ci/write-backend-env.sh" "$BATS_TEST_TMPDIR/backend.env"

  [ "$status" -ne 0 ]
  [[ "$output" == *"JWT_SECRET è vuota"* ]]
}

# --- guard: development, and the key of CT 171 -----------------------------------------

@test "testing guard: development is deployed, main is not, DEPLOY_ANY_BRANCH overrides" {
  export DEPLOY_BRANCH=development ENV_LABEL=testing
  CI_COMMIT_BRANCH=development run sh "$CICD_DIR/ci/guard-branch.sh"
  assert_success
  [[ "$output" == *"rilascio di testing"* ]]

  CI_COMMIT_BRANCH=main run sh "$CICD_DIR/ci/guard-branch.sh"
  [ "$status" -eq 1 ]
  [[ "$output" == *"testing si pubblica da development"* ]]

  CI_COMMIT_BRANCH=feat/x DEPLOY_ANY_BRANCH=yes run sh "$CICD_DIR/ci/guard-branch.sh"
  assert_success
  [[ "$output" == *"deploy in testing del branch feat/x"* ]]
}

@test "cicd/known_hosts has the key of the testing server, and not production's" {
  CI_COMMIT_BRANCH=development DEPLOY_BRANCH=development DEPLOY_HOST=192.168.1.171 run sh "$CICD_DIR/ci/guard-branch.sh"
  assert_success
  grep -qE '^192\.168\.1\.171 ssh-ed25519 AAAA[A-Za-z0-9+/=]+$' "$CICD_DIR/known_hosts"
  # two servers, two different keys
  [ "$(grep -E '^192\.168\.1\.17[01] ssh-ed25519' "$CICD_DIR/known_hosts" | awk '{ print $3 }' | sort -u | wc -l)" -eq 2 ]
}

# --- .woodpecker/testing.yaml ------------------------------------------------------------

@test "testing pipeline: no \$ in it (Woodpecker would substitute it)" {
  if grep -n '\$' "$YAML"; then return 1; fi
}

@test "testing pipeline: manual only, and the steps in the safe order, without version, APK or release" {
  grep -qx "  - event: manual" "$YAML"
  sed -n 's|^  - name: ||p' "$YAML" | tr '\n' ' ' > "$BATS_TEST_TMPDIR/steps"
  [ "$(cat "$BATS_TEST_TMPDIR/steps")" = "postgres-test branch notify-start shellcheck bats backend-checks frontend-build db-backup db-backup-store migrate db-privileges deploy-backend deploy-frontend notify-end " ]
  if grep -qiE 'GITHUB_TOKEN|ANDROID_|version\.sh|github-release' "$YAML"; then
    echo "testing publishes versions, tags or releases"; return 1
  fi
}

@test "testing pipeline: the checks run side by side, the database only after all of them" {
  # every step declares depends_on: Woodpecker starts at once any step that
  # does not, as soon as one step uses it (F9-08)
  awk '/^  - name: / { name = $3 } /^    depends_on: / { sub(/^    depends_on: /, ""); print name " " $0 }' "$YAML" \
    > "$BATS_TEST_TMPDIR/graph"
  printf '%s\n' \
    'branch []' \
    'notify-start [branch]' \
    'shellcheck [branch]' \
    'bats [branch]' \
    'backend-checks [branch]' \
    'frontend-build [branch]' \
    'db-backup [shellcheck, bats, backend-checks, frontend-build]' \
    'db-backup-store [db-backup]' \
    'migrate [db-backup-store]' \
    'db-privileges [migrate]' \
    'deploy-backend [db-privileges]' \
    'deploy-frontend [deploy-backend]' \
    'notify-end [deploy-frontend]' > "$BATS_TEST_TMPDIR/expected"
  diff -u "$BATS_TEST_TMPDIR/expected" "$BATS_TEST_TMPDIR/graph"
}

@test "testing pipeline: every secret but the Telegram ones ends in _TEST, and they are exactly those created" {
  sed -n 's|^ *from_secret: *||p' "$YAML" | sort -u > "$BATS_TEST_TMPDIR/used"
  # one bot and one chat for both environments (GH-25)
  if grep -v -e '_TEST$' -e '^TELEGRAM_' "$BATS_TEST_TMPDIR/used"; then echo "a secret without _TEST"; return 1; fi
  sort > "$BATS_TEST_TMPDIR/created" <<'EOF'
BGG_API_TOKEN_TEST
GOOGLE_CLIENT_ID_TEST
GOOGLE_CLIENT_SECRET_TEST
JWT_SECRET_TEST
POSTGRES_DB_APP_PASSWORD_TEST
POSTGRES_DB_MIGRATIONS_PASSWORD_TEST
SEQ_API_KEY_TEST
SSH_KEY_DEPLOY_TEST
TELEGRAM_BOT_TOKEN
TELEGRAM_CHAT_ID
TOKEN_ENCRYPTION_KEY_TEST
EOF
  diff -u "$BATS_TEST_TMPDIR/created" "$BATS_TEST_TMPDIR/used"
}

@test "testing pipeline: a secret copied into the .env is the variable of the app plus _TEST" {
  awk '/^ *[A-Z_]+: *$/ { key = $1; sub(":", "", key); next }
       /^ *from_secret:/ { print key, $2 }' "$YAML" | sort -u > "$BATS_TEST_TMPDIR/bound"
  sed -n 's|^ *line \([A-Z_]*\) "\$\([A-Z_]*\)"$|\1 \2|p' "$CICD_DIR/ci/write-backend-env.sh" > "$BATS_TEST_TMPDIR/written"
  [ -s "$BATS_TEST_TMPDIR/written" ]

  bad=0
  while read -r env_name variable; do
    secret=$(awk -v v="$variable" '$1 == v { print $2 }' "$BATS_TEST_TMPDIR/bound" | head -n1)
    [ -n "$secret" ] || continue
    if [ "$env_name" != "$variable" ] || [ "$secret" != "${env_name}_TEST" ]; then
      echo "$env_name nel .env viene dal segreto $secret (variabile $variable)"
      bad=1
    fi
  done < "$BATS_TEST_TMPDIR/written"
  [ "$bad" -eq 0 ]
}

@test "testing pipeline: it never touches production" {
  # no production host, folder, service, database, role, URL or cookie domain
  if grep -nE '192\.168\.1\.170|/opt/boardgame-hub([^-]|$)|SERVICE_NAME: boardgame$|DEPLOY_USER: boardgame$|DB_NAME: boardgame_hub$|boardgame_hub_(app|migrations)$|[^-]boardgamehub\.kranather|[^-]api\.kranather|COOKIE_DOMAIN: \.kranather|APP_ENVIRONMENT: production|REACT_APP_ENV: production' "$YAML"; then
    echo "production values in testing.yaml"; return 1
  fi
}

@test "testing pipeline: the database, roles and server are the -testing ones" {
  [ "$(grep -c "DB_NAME: boardgame_hub_testing" "$YAML")" -eq 4 ]
  [ "$(grep -c "DB_MIGRATIONS_USER: boardgame_hub_migrations_testing" "$YAML")" -eq 3 ]
  [ "$(grep -c "DB_APP_USER: boardgame_hub_app_testing" "$YAML")" -eq 3 ]
  [ "$(grep -c "DEPLOY_ROOT: /opt/boardgame-hub-test$" "$YAML")" -eq 3 ]
  grep -q "DEPLOY_HOST: 192.168.1.171" "$YAML"
  grep -q "ENV_LABEL: testing" "$YAML"
}

@test "testing pipeline: every image has a fixed version, none is :latest or untagged" {
  local image bad=0
  while read -r image; do
    case "$image" in
      *@sha256:*) ;;
      *:latest|*:master|*:nightly) echo "moving tag: $image"; bad=1 ;;
      *:*) ;;
      *) echo "no tag: $image"; bad=1 ;;
    esac
  done < <(sed -n 's/^ *image: *//p' "$YAML")
  [ "$bad" -eq 0 ]
}

@test "testing pipeline: the test database is made fast before pytest" {
  tune=$(grep -n 'cicd/ci/fast_test_database.py' "$YAML" | cut -d: -f1)
  tests=$(grep -n '^      - .*cicd/ci/run_backend_tests.py' "$YAML" | cut -d: -f1)
  [ -n "$tune" ] && [ -n "$tests" ]
  [ "$tune" -lt "$tests" ]
}

# --- which workflow starts on a manual run -------------------------------------------------

@test "workflows: a manual run starts production on main and testing on development, never both" {
  local prod="$REPO_DIR/.woodpecker/production.yaml"
  # the evaluate of the top-level `when` (the first one in each file)
  prod_when=$(grep -m1 "^    evaluate: " "$prod")
  test_when=$(grep -m1 "^    evaluate: " "$YAML")
  [ "$prod_when" = "    evaluate: 'DEPLOY_TARGET == \"production\" || (DEPLOY_TARGET != \"testing\" && CI_COMMIT_BRANCH == \"main\")'" ]
  [ "$test_when" = "    evaluate: 'DEPLOY_TARGET == \"testing\" || (DEPLOY_TARGET != \"production\" && CI_COMMIT_BRANCH == \"development\")'" ]
  # it sits right under `when:` / `- event: manual`, before the services and steps
  [ "$(grep -n "^when:" "$prod" | head -1 | cut -d: -f1)" -lt "$(grep -n "^services:" "$prod" | cut -d: -f1)" ]
  grep -A2 "^when:" "$YAML" | grep -q "evaluate"
}

@test "workflows: the two conditions cannot be true together unless a target says so" {
  # truth table of the two expressions, written out: (branch, DEPLOY_TARGET) -> who starts
  starts() { # <branch> <target> -> "production", "testing", "both" or "none"
    local branch=$1 target=$2 p=0 t=0
    if [ "$target" = production ] || { [ "$target" != testing ] && [ "$branch" = main ]; }; then p=1; fi
    if [ "$target" = testing ] || { [ "$target" != production ] && [ "$branch" = development ]; }; then t=1; fi
    if [ $p = 1 ] && [ $t = 1 ]; then echo both; elif [ $p = 1 ]; then echo production
    elif [ $t = 1 ]; then echo testing; else echo none; fi
  }
  [ "$(starts main "")" = production ]
  [ "$(starts development "")" = testing ]
  [ "$(starts feat/x "")" = none ]
  [ "$(starts feat/x production)" = production ]
  [ "$(starts feat/x testing)" = testing ]
  [ "$(starts main testing)" = testing ]
  [ "$(starts development production)" = production ]
  local branch target
  for branch in main development feat/x; do
    for target in "" production testing; do
      [ "$(starts "$branch" "$target")" != both ]
    done
  done
}
