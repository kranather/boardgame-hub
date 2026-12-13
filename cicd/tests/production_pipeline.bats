#!/usr/bin/env bats
# Each @test runs in its own subshell: the exports below are meant to stay
# local to it (SC2030/SC2031). NGINX_FILE is set by run_nginx (SC2153).
# shellcheck disable=SC2030,SC2031,SC2153
# Production on CT 170 with Woodpecker (F9-03): nginx site, backend behind
# nginx, health checks, and the scripts of .woodpecker/production.yaml.

load test_helper

with_env_file() { # <env>: the .env the pipeline copies with the backend
  use_env "$1"
  touch "$DIR/.env"
}

# A copy of the repository files the CI scripts use, with a known_hosts entry
# for the deploy server, and HOME inside the test folder (ssh-setup writes
# ~/.ssh). Sets REPO.
fake_repo() {
  REPO="$BATS_TEST_TMPDIR/repo"
  mkdir -p "$REPO/cicd" "$REPO/backend" "$REPO/frontend/build" "$REPO/docs/database"
  cp -r "$CICD_DIR/ci" "$CICD_DIR/systemd" "$CICD_DIR/nginx" "$REPO/cicd/"
  cp "$CICD_DIR"/*.sh "$REPO/cicd/"
  cp "$REPO_DIR/docs/database/check_app_privileges.sql" "$REPO/docs/database/"
  echo "192.168.1.170 ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAItestkey" > "$REPO/cicd/known_hosts"
  echo "<html></html>" > "$REPO/frontend/build/index.html"
  export HOME="$BATS_TEST_TMPDIR/home"
  mkdir -p "$HOME"
}

# Everything write-backend-env.sh and remote-deploy.sh need, as set by
# the deploy-backend step (fake values).
backend_step_env() {
  export DEPLOY_HOST=192.168.1.170 DEPLOY_USER=boardgame DEPLOY_ROOT=/opt/boardgame-hub
  export SERVICE_NAME=boardgame BACKEND_PORT=8001 BIND_HOST=127.0.0.1
  export SSH_KEY="fake-private-key"
  export APP_ENVIRONMENT=production APP_URL=https://boardgamehub.kranather.eu
  export API_URL=https://api.kranather.eu COOKIE_DOMAIN=.kranather.eu
  export CORS_ORIGINS=https://boardgamehub.kranather.eu,https://localhost,capacitor://localhost
  export GOOGLE_REDIRECT_URI=https://api.kranather.eu/api/auth/google/callback
  export SENDER_EMAIL_FROM=noreply@mail.example SEQ_URL=http://192.168.1.169:5341
  export DB_HOST=192.168.1.106 DB_PORT=5432 DB_NAME=boardgame_hub DB_APP_USER=boardgame_hub_app
  export DB_APP_PASSWORD='p@ss:w/rd#?%' JWT_SECRET=jwt TOKEN_ENCRYPTION_KEY=fernet
  export GOOGLE_CLIENT_ID=gid GOOGLE_CLIENT_SECRET=gsecret BGG_API_TOKEN=bgg
  export EMAIL_API_TOKEN=resend SEQ_API_KEY=seq CI_COMMIT_SHA=abc1234
}

# --- nginx site (deploy-nginx.sh) -------------------------------------------------

@test "nginx: first deploy installs the site, checks it and reloads nginx" {
  run_nginx "$NGINX_PRODUCTION"

  assert_success
  assert_calls_match "nginx.fresh.calls"
  sed "s|$ROOT||g" "$NGINX_FILE" > "$BATS_TEST_TMPDIR/site.actual"
  assert_matches_fixture "boardgame-hub.conf" "$BATS_TEST_TMPDIR/site.actual"
}

@test "nginx: a configuration that fails nginx -t is replaced by the previous one" {
  run_nginx "$NGINX_PRODUCTION"
  assert_success
  echo "# the configuration in use" > "$NGINX_FILE"
  : > "$CALLS"

  export FAKE_NGINX_TEST_STATUS=1
  run_nginx "$NGINX_PRODUCTION"

  [ "$status" -ne 0 ]
  [[ "$output" == *"ripristino la precedente"* ]]
  [ "$(cat "$NGINX_FILE")" = "# the configuration in use" ]
  not_called "systemctl reload nginx"
}

@test "nginx: without the React build nothing is touched" {
  export NO_BUILD=1
  run_nginx "$NGINX_PRODUCTION"

  [ "$status" -ne 0 ]
  [[ "$output" == *"index.html non c'è"* ]]
  [ ! -s "$CALLS" ]
}

@test "nginx: a site that does not answer fails the deploy" {
  export FAKE_CURL_FAIL=1
  run_nginx "$NGINX_PRODUCTION"

  [ "$status" -ne 0 ]
  called "systemctl reload nginx"
}

@test "nginx: values that would break the configuration are refused" {
  run bash "$CICD_DIR/deploy-nginx.sh" boardgame-hub /opt/x 8001 "evil.host; include /etc/passwd" api.example
  [ "$status" -eq 2 ]
  run bash "$CICD_DIR/deploy-nginx.sh" boardgame-hub relative 8001 app.example api.example
  [ "$status" -eq 2 ]
  run bash "$CICD_DIR/deploy-nginx.sh" boardgame-hub /opt/x 8001
  [ "$status" -eq 2 ]
  [ ! -s "$CALLS" ]
}

# --- real address of the user behind Cloudflare and NPM (F8-13) -------------------

@test "nginx: only the reverse proxy may say who the user is" {
  run_nginx "$NGINX_PRODUCTION"
  assert_success
  grep -qxF "set_real_ip_from 192.168.1.168;" "$NGINX_FILE"
  grep -qxF "real_ip_header CF-Connecting-IP;" "$NGINX_FILE"
  # no other source, and no network instead of a single address
  [ "$(grep -c '^set_real_ip_from' "$NGINX_FILE")" -eq 1 ]
}

@test "nginx: the backend gets the user's address, not a chain a client could extend" {
  run_nginx "$NGINX_PRODUCTION"
  assert_success
  grep -qF "proxy_set_header X-Forwarded-For \$remote_addr;" "$NGINX_FILE"
  if grep -q 'proxy_add_x_forwarded_for' "$NGINX_FILE"; then echo "X-Forwarded-For still appends to the client's"; return 1; fi
}

@test "nginx: a proxy address that is not a single IPv4 address is refused" {
  local bad
  for bad in "192.168.1.0/24" "any" "192.168.1" "192.168.1.168; allow all" "0.0.0.0/0"; do
    run bash "$CICD_DIR/deploy-nginx.sh" boardgame-hub /opt/x 8001 app.example api.example "$bad"
    [ "$status" -eq 2 ]
  done
  [ ! -s "$CALLS" ]
}

@test "backend unit: uvicorn trusts forwarded headers only from this machine" {
  with_env_file "$ENV_BACKEND"
  export BIND_HOST=127.0.0.1
  run_env "$ENV_BACKEND"
  assert_success
  grep -q -- "--proxy-headers --forwarded-allow-ips 127.0.0.1$" <(sed "s|$ROOT||g" "$UNIT")
}

# --- backend behind nginx, health check (F8-05) -------------------------------------

@test "backend: BIND_HOST=127.0.0.1 puts uvicorn on localhost only" {
  with_env_file "$ENV_BACKEND"
  export BIND_HOST=127.0.0.1
  run_env "$ENV_BACKEND"

  assert_success
  grep -qxF "ExecStart=/opt/boardgame-hub/backend/venv/bin/uvicorn server:app --host 127.0.0.1 --port 8001 --proxy-headers --forwarded-allow-ips 127.0.0.1" <(sed "s|$ROOT||g" "$UNIT")
}

@test "backend: an invalid BIND_HOST stops before touching the service" {
  with_env_file "$ENV_BACKEND"
  installed_units boardgame
  export BIND_HOST=192.168.1.170
  run_env "$ENV_BACKEND"

  [ "$status" -eq 2 ]
  not_called "systemctl stop boardgame"
}

@test "backend: the deploy fails if the service does not answer after the restart" {
  with_env_file "$ENV_BACKEND"
  export FAKE_CURL_FAIL=1
  run_env "$ENV_BACKEND"

  [ "$status" -ne 0 ]
  [[ "$output" == *"non risponde"* ]]
  called "systemctl restart boardgame"
  called "curl -fsS -o /dev/null --max-time 5 http://127.0.0.1:8001/api/health"
}

# --- CI scripts ------------------------------------------------------------------------

@test "guard: main is released, another branch only with DEPLOY_ANY_BRANCH=yes" {
  fake_repo
  CI_COMMIT_BRANCH=main run sh "$REPO/cicd/ci/guard-branch.sh"
  assert_success

  CI_COMMIT_BRANCH=development run sh "$REPO/cicd/ci/guard-branch.sh"
  [ "$status" -eq 1 ]
  [[ "$output" == *"DEPLOY_ANY_BRANCH=yes"* ]]

  CI_COMMIT_BRANCH=development DEPLOY_ANY_BRANCH=yes run sh "$REPO/cicd/ci/guard-branch.sh"
  assert_success
  [[ "$output" == *"niente APK"* ]]
}

@test "guard: a deploy server missing from cicd/known_hosts stops the pipeline at once" {
  fake_repo
  CI_COMMIT_BRANCH=main DEPLOY_HOST=192.168.1.170 run sh "$REPO/cicd/ci/guard-branch.sh"
  assert_success

  # 192.168.1.17 must not match 192.168.1.170
  CI_COMMIT_BRANCH=main DEPLOY_HOST=192.168.1.17 run sh "$REPO/cicd/ci/guard-branch.sh"
  [ "$status" -eq 1 ]
  [[ "$output" == *"non è in cicd/known_hosts"* ]]
}

@test "db urls: passwords are URL-encoded" {
  # shellcheck source=cicd/ci/db-urls.sh
  source "$CICD_DIR/ci/db-urls.sh"
  DB_HOST=192.168.1.106 DB_PORT=5432 DB_NAME=boardgame_hub
  DB_APP_USER=boardgame_hub_app DB_APP_PASSWORD='p@ss:w/rd#?% x'
  DB_MIGRATIONS_USER=boardgame_hub_migrations DB_MIGRATIONS_PASSWORD='a+b'

  build_db_urls --with-migrations

  [ "$DATABASE_URL_APP" = "postgresql+asyncpg://boardgame_hub_app:p%40ss%3Aw%2Frd%23%3F%25%20x@192.168.1.106:5432/boardgame_hub" ]
  [ "$DATABASE_URL_MIGRATIONS" = "postgresql+asyncpg://boardgame_hub_migrations:a%2Bb@192.168.1.106:5432/boardgame_hub" ]
}

@test "db urls: a missing password is an error, not an empty URL" {
  # shellcheck source=cicd/ci/db-urls.sh
  source "$CICD_DIR/ci/db-urls.sh"
  DB_HOST=h DB_PORT=5432 DB_NAME=d DB_APP_USER=u DB_APP_PASSWORD=""

  run build_db_urls
  [ "$status" -ne 0 ]
  [[ "$output" == *"DB_APP_PASSWORD è vuota"* ]]
}

@test "backend .env: every variable, values in single quotes, mode 600" {
  backend_step_env
  run bash "$CICD_DIR/ci/write-backend-env.sh" "$BATS_TEST_TMPDIR/backend.env"

  assert_success
  local env="$BATS_TEST_TMPDIR/backend.env"
  grep -qxF "ENVIRONMENT='production'" "$env"
  grep -qxF "DATABASE_URL_APP='postgresql+asyncpg://boardgame_hub_app:p%40ss%3Aw%2Frd%23%3F%25@192.168.1.106:5432/boardgame_hub'" "$env"
  grep -qxF "SEQ_URL='http://192.168.1.169:5341'" "$env"
  grep -qxF "APP_VERSION='abc1234'" "$env"
  grep -qxF "DEADLINE_SCHEDULER_DISABLED='0'" "$env"
  # closed unless the pipeline opens it (Q6)
  grep -qxF "REGISTRATION_ENABLED='false'" "$env"
  # the migrations role never reaches the server
  ! grep -q "MIGRATIONS" "$env" || { echo "migrations URL in the server .env"; return 1; }
  if [[ "$OSTYPE" != msys* && "$OSTYPE" != cygwin* ]]; then
    [ "$(stat -c %a "$env")" = "600" ]
  fi
}

@test "backend .env: a missing secret stops the deploy" {
  backend_step_env
  export JWT_SECRET=""
  run bash "$CICD_DIR/ci/write-backend-env.sh" "$BATS_TEST_TMPDIR/backend.env"

  [ "$status" -ne 0 ]
  [[ "$output" == *"JWT_SECRET è vuota"* ]]
}

@test "backend .env: a value with a single quote is refused" {
  backend_step_env
  export BGG_API_TOKEN="it's"
  run bash "$CICD_DIR/ci/write-backend-env.sh" "$BATS_TEST_TMPDIR/backend.env"

  [ "$status" -ne 0 ]
  [[ "$output" == *"BGG_API_TOKEN contiene un apice"* ]]
}

@test "db privileges: passes with tables and no problems" {
  fake_repo
  export DB_HOST=192.168.1.106 DB_PORT=5432 DB_NAME=boardgame_hub DB_APP_USER=boardgame_hub_app
  export DB_MIGRATIONS_USER=boardgame_hub_migrations DB_MIGRATIONS_PASSWORD=secret
  export FAKE_PSQL_OUTPUT='9\n'

  run bash "$REPO/cicd/ci/check-db-privileges.sh"

  assert_success
  called "psql -X -At -h 192.168.1.106 -p 5432 -U boardgame_hub_migrations -d boardgame_hub -v app=boardgame_hub_app -f $REPO/docs/database/check_app_privileges.sql PGPASSWORD=secret"
}

@test "db privileges: fails on an empty schema or a missing privilege" {
  fake_repo
  export DB_HOST=h DB_PORT=5432 DB_NAME=d DB_APP_USER=app DB_MIGRATIONS_USER=mig DB_MIGRATIONS_PASSWORD=s

  export FAKE_PSQL_OUTPUT='0\n'
  run bash "$REPO/cicd/ci/check-db-privileges.sh"
  [ "$status" -ne 0 ]
  [[ "$output" == *"nessuna tabella"* ]]

  export FAKE_PSQL_OUTPUT='9\nusers|INSERT\n'
  run bash "$REPO/cicd/ci/check-db-privileges.sh"
  [ "$status" -ne 0 ]
  [[ "$output" == *"users|INSERT"* ]]
}

@test "remote deploy backend: code, .env, tools, then deploy-backend.sh behind nginx" {
  fake_repo
  backend_step_env

  run bash "$REPO/cicd/ci/remote-deploy.sh" backend

  assert_success
  # strict host key checking with the key of the repository
  grep -qxF "    StrictHostKeyChecking yes" "$HOME/.ssh/config"
  grep -qxF "    UserKnownHostsFile $REPO/cicd/known_hosts" "$HOME/.ssh/config"
  calls_log | sed -E 's|/tmp/[^ ]+|<tmp>|g; s|'"$BATS_TEST_TMPDIR"'[^ ]*|<tmp>|g' > "$BATS_TEST_TMPDIR/calls.actual"
  assert_matches_fixture "remote-deploy-backend.calls" "$BATS_TEST_TMPDIR/calls.actual"
}

@test "remote deploy frontend: React build, tools, then deploy-nginx.sh" {
  fake_repo
  export DEPLOY_HOST=192.168.1.170 DEPLOY_USER=boardgame DEPLOY_ROOT=/opt/boardgame-hub
  export SERVICE_NAME=boardgame BACKEND_PORT=8001 SSH_KEY=fake
  export NGINX_SITE=boardgame-hub APP_HOST=boardgamehub.kranather.eu API_HOST=api.kranather.eu
  export TRUSTED_PROXY=192.168.1.168

  run bash "$REPO/cicd/ci/remote-deploy.sh" frontend

  assert_success
  assert_calls_match "remote-deploy-frontend.calls"
}

@test "remote deploy: a server not in known_hosts gets no connection at all" {
  fake_repo
  backend_step_env
  export DEPLOY_HOST=192.168.1.171

  run bash "$REPO/cicd/ci/remote-deploy.sh" backend

  [ "$status" -ne 0 ]
  [ ! -s "$CALLS" ]
}

@test "cicd/known_hosts has the key of the production server" {
  CI_COMMIT_BRANCH=main DEPLOY_HOST=192.168.1.170 run sh "$CICD_DIR/ci/guard-branch.sh"
  assert_success
  grep -qE '^192\.168\.1\.170 ssh-ed25519 AAAA[A-Za-z0-9+/=]+$' "$CICD_DIR/known_hosts"
}

# --- .woodpecker/production.yaml -------------------------------------------------------

@test "woodpecker: no \$ in the pipeline (Woodpecker would substitute it)" {
  if grep -n '\$' "$REPO_DIR/.woodpecker/production.yaml"; then return 1; fi
}

@test "woodpecker: a secret copied into the backend .env keeps the name of the variable" {
  # step variables that come from a secret: "NAME SECRET"
  awk '/^ *[A-Z_]+: *$/ { key = $1; sub(":", "", key); next }
       /^ *from_secret:/ { print key, $2 }' "$REPO_DIR/.woodpecker/production.yaml" \
    | sort -u > "$BATS_TEST_TMPDIR/bound"
  # .env lines written as-is from one variable: line NAME "$VARIABLE"
  sed -n 's|^ *line \([A-Z_]*\) "\$\([A-Z_]*\)"$|\1 \2|p' "$CICD_DIR/ci/write-backend-env.sh" > "$BATS_TEST_TMPDIR/written"
  [ -s "$BATS_TEST_TMPDIR/written" ]

  bad=0
  while read -r env_name variable; do
    secret=$(awk -v v="$variable" '$1 == v { print $2 }' "$BATS_TEST_TMPDIR/bound" | head -n1)
    [ -n "$secret" ] || continue
    if [ "$env_name" != "$variable" ] || [ "$secret" != "$env_name" ]; then
      echo "$env_name nel .env viene dal segreto $secret (variabile $variable)"
      bad=1
    fi
  done < "$BATS_TEST_TMPDIR/written"
  [ "$bad" -eq 0 ]
}

@test "woodpecker: the secrets used are exactly those created for production" {
  sed -n 's|^ *from_secret: *||p' "$REPO_DIR/.woodpecker/production.yaml" | sort -u > "$BATS_TEST_TMPDIR/used"
  sort > "$BATS_TEST_TMPDIR/created" <<'EOF'
ANDROID_KEYSTORE_BASE64
ANDROID_KEYSTORE_PASSWORD
ANDROID_KEY_ALIAS
ANDROID_KEY_PASSWORD
BGG_API_TOKEN
EMAIL_API_TOKEN
GITHUB_TOKEN
GOOGLE_CLIENT_ID
GOOGLE_CLIENT_SECRET
JWT_SECRET
POSTGRES_DB_APP_PASSWORD
POSTGRES_DB_MIGRATIONS_PASSWORD
SEQ_API_KEY
SSH_KEY_DEPLOY
TELEGRAM_BOT_TOKEN
TELEGRAM_CHAT_ID
TOKEN_ENCRYPTION_KEY
EOF
  diff -u "$BATS_TEST_TMPDIR/created" "$BATS_TEST_TMPDIR/used"
}

@test "woodpecker: the test database is made fast before pytest" {
  yaml="$REPO_DIR/.woodpecker/production.yaml"
  tune=$(grep -n 'cicd/ci/fast_test_database.py' "$yaml" | cut -d: -f1)
  tests=$(grep -n '^      - .*cicd/ci/run_backend_tests.py' "$yaml" | cut -d: -f1)
  [ -n "$tune" ] && [ -n "$tests" ]
  [ "$tune" -lt "$tests" ]
  grep -q '"fsync": "off"' "$CICD_DIR/ci/fast_test_database.py"
}

@test "woodpecker: every image has a fixed version, none is :latest or untagged" {
  local image bad=0
  while read -r image; do
    case "$image" in
      *@sha256:*) ;;                     # fixed by digest
      *:latest|*:master|*:nightly) echo "moving tag: $image"; bad=1 ;;
      *:*) ;;                            # numbered tag
      *) echo "no tag: $image"; bad=1 ;;
    esac
  done < <(sed -n 's/^ *image: *//p' "$REPO_DIR/.woodpecker/production.yaml")
  [ "$bad" -eq 0 ]
}

@test "woodpecker: manual only, and the steps in the safe order" {
  local file="$REPO_DIR/.woodpecker/production.yaml"
  grep -qx "  - event: manual" "$file"
  sed -n 's|^  - name: ||p' "$file" | tr '\n' ' ' > "$BATS_TEST_TMPDIR/steps"
  [ "$(cat "$BATS_TEST_TMPDIR/steps")" = "postgres-test branch notify-start shellcheck bats backend-checks version frontend-build db-backup db-backup-store migrate db-privileges deploy-backend deploy-frontend build-apk release notify-end notify-end-branch " ]
}

@test "woodpecker: the checks and the version run side by side, the database only after all of them" {
  local file="$REPO_DIR/.woodpecker/production.yaml"
  # every step declares depends_on: Woodpecker starts at once any step that
  # does not, as soon as one step uses it (F9-08)
  awk '/^  - name: / { name = $3 } /^    depends_on: / { sub(/^    depends_on: /, ""); print name " " $0 }' "$file"     > "$BATS_TEST_TMPDIR/graph"
  printf '%s
'     'branch []'     'notify-start [branch]'     'shellcheck [branch]'     'bats [branch]'     'backend-checks [branch]'     'version [branch]'     'frontend-build [version]'     'db-backup [shellcheck, bats, backend-checks, frontend-build]'     'db-backup-store [db-backup]'     'migrate [db-backup-store]'     'db-privileges [migrate]'     'deploy-backend [db-privileges]'     'deploy-frontend [deploy-backend]'     'build-apk [deploy-frontend]'     'release [build-apk]'     'notify-end [release]'     'notify-end-branch [deploy-frontend]' > "$BATS_TEST_TMPDIR/expected"
  diff -u "$BATS_TEST_TMPDIR/expected" "$BATS_TEST_TMPDIR/graph"
  # the frontend build waits for `version`, so `version` has no `when` of its
  # own: it skips by itself outside main (version.sh)
  if sed -n '/^  - name: version$/,/^  - name: frontend-build$/p' "$file" | grep -q "when:"; then
    echo "version has a when: a skipped dependency of the frontend build"; return 1
  fi
}

@test "version.sh: outside main it does nothing, and touches neither git nor the files" {
  run env GITHUB_TOKEN=t CI_REPO=owner/repo CI_COMMIT_BRANCH=development bash "$CICD_DIR/ci/version.sh" prepare

  assert_success
  [[ "$output" == *"not main"* ]]
}
