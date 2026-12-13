#!/usr/bin/env bats
# cicd/ci/notify-telegram.sh (GH-25) and its steps in the two pipelines.

load test_helper

SCRIPT="$CICD_DIR/ci/notify-telegram.sh"
TOKEN=123456:fake-token

setup() {
  common_setup
  unset TELEGRAM_BOT_TOKEN TELEGRAM_CHAT_ID ENV_LABEL
  export REQUEST="$BATS_TEST_TMPDIR/request"
  # curl: keeps its arguments and its standard input (the URL with the token),
  # prints FAKE_BODY and the HTTP code FAKE_HTTP_CODE, and exits with FAKE_CURL_STATUS
  cat > "$FAKE_BIN/curl" <<'FAKE'
#!/usr/bin/env bash
printf '%s\n' "$@" > "$REQUEST"
cat > "$REQUEST.config"
echo "curl: (fake) https://api.telegram.org/bot123456:fake-token/sendMessage" >&2
printf '%s\n%s' "${FAKE_BODY:-}" "${FAKE_HTTP_CODE:-200}"
exit "${FAKE_CURL_STATUS:-0}"
FAKE
  # git: the title of the commit, or failure with FAKE_GIT_FAIL=1
  cat > "$FAKE_BIN/git" <<'FAKE'
#!/usr/bin/env bash
[ "${FAKE_GIT_FAIL:-0}" != 1 ] || exit 128
echo "feat: a title"
FAKE
  chmod +x "$FAKE_BIN/curl" "$FAKE_BIN/git"

  export TELEGRAM_BOT_TOKEN="$TOKEN" TELEGRAM_CHAT_ID=-100200
  export ENV_LABEL=testing CI_COMMIT_BRANCH=development
  export CI_COMMIT_SHA=0123456789abcdef0123456789abcdef01234567
  export CI_PIPELINE_URL=https://ci.example/repos/1/pipeline/7
}

sent() { grep -qxF -- "$1" "$REQUEST"; }

@test "start: environment, branch, short commit, title and link" {
  run bash "$SCRIPT" start

  assert_success
  sent "chat_id=-100200"
  sent "text=BoardGame Hub · testing: 🚀 started"
  sent "development @ 01234567"
  sent "feat: a title"
  sent "https://ci.example/repos/1/pipeline/7"
}

@test "end: success and failure come from CI_PIPELINE_STATUS" {
  CI_PIPELINE_STATUS=success run bash "$SCRIPT" end
  assert_success
  sent "text=BoardGame Hub · testing: ✅ success"

  CI_PIPELINE_STATUS=failure run bash "$SCRIPT" end
  assert_success
  sent "text=BoardGame Hub · testing: ❌ failure"
}

@test "without git the title is the first line of CI_COMMIT_MESSAGE" {
  export FAKE_GIT_FAIL=1 CI_COMMIT_MESSAGE=$'fix: from the CI\n\nbody'

  run bash "$SCRIPT" start

  assert_success
  sent "fix: from the CI"
  if grep -qx body "$REQUEST"; then return 1; fi
}

@test "the token reaches curl on standard input only, and never the log" {
  run bash "$SCRIPT" start

  grep -qxF "url = \"https://api.telegram.org/bot$TOKEN/sendMessage\"" "$REQUEST.config"
  if grep -q "$TOKEN" "$REQUEST"; then return 1; fi
  [[ "$output" != *"$TOKEN"* ]]
  grep -qxF -- "--max-time" "$REQUEST"
}

@test "curl fails or Telegram refuses: a warning, exit status 0, no token" {
  FAKE_CURL_STATUS=28 FAKE_HTTP_CODE=000 run bash "$SCRIPT" start
  assert_success
  [[ "$output" == *"curl è uscito con 28"* ]]
  [[ "$output" != *"$TOKEN"* ]]

  FAKE_HTTP_CODE=401 run bash "$SCRIPT" start
  assert_success
  [[ "$output" == *"Telegram ha risposto 401"* ]]
  [[ "$output" != *"$TOKEN"* ]]
}

@test "Telegram refuses: the log says why" {
  FAKE_HTTP_CODE=400 FAKE_BODY='{"ok":false,"error_code":400,"description":"Bad Request: chat not found"}' \
    run bash "$SCRIPT" start

  assert_success
  [[ "$output" == *"Telegram ha risposto 400: Bad Request: chat not found"* ]]
}

@test "missing secrets or wrong argument: a warning, exit status 0, no request" {
  TELEGRAM_CHAT_ID="" run bash "$SCRIPT" start
  assert_success
  [[ "$output" == *"vuoti"* ]]

  run bash "$SCRIPT" other
  assert_success
  [[ "$output" == *"uso:"* ]]

  [ ! -e "$REQUEST" ]
}

@test "pipelines: the notification steps never fail the run, and the end ones run after a failure too" {
  local yaml name block
  for yaml in testing production; do
    while read -r name; do
      block=$(awk -v n="$name" '/^  - name: / { found = ($3 == n) } found' "$REPO_DIR/.woodpecker/$yaml.yaml")
      grep -qx "    failure: ignore" <<< "$block"
      grep -qx "      ENV_LABEL: $yaml" <<< "$block"
      case "$name" in
        notify-start) grep -qx "      - bash cicd/ci/notify-telegram.sh start" <<< "$block" ;;
        *)
          grep -qx "      - bash cicd/ci/notify-telegram.sh end" <<< "$block"
          grep -qE "^ +(- )?status: \[success, failure\]$" <<< "$block"
          ;;
      esac
    done < <(sed -n 's|^  - name: \(notify-.*\)$|\1|p' "$REPO_DIR/.woodpecker/$yaml.yaml")
  done
}
