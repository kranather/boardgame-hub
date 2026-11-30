#!/usr/bin/env bats
# cicd/ci/build-apk.sh (F8-17): Capacitor and Gradle run quietly, their full
# output is shown only when they fail. Fake npx, node and gradlew.
# Each @test runs in its own subshell: the exports stay local to it.
# shellcheck disable=SC2030,SC2031

load test_helper

setup() {
  common_setup
  REPO="$BATS_TEST_TMPDIR/repo"
  mkdir -p "$REPO/cicd" "$REPO/frontend/build" "$REPO/frontend/android"
  cp -r "$CICD_DIR/ci" "$REPO/cicd/"
  echo "<html></html>" > "$REPO/frontend/build/index.html"

  # npx cap sync: 500 lines of output, exit FAKE_NPX_STATUS
  cat > "$FAKE_BIN/npx" <<'EOF'
#!/usr/bin/env bash
echo "npx $*" >> "$CALLS"
for i in $(seq 1 500); do echo "capacitor line $i"; done
exit "${FAKE_NPX_STATUS:-0}"
EOF
  # node -p ...version: the version of package.json
  cat > "$FAKE_BIN/node" <<'EOF'
#!/usr/bin/env bash
echo "1.2.3"
EOF
  chmod +x "$FAKE_BIN/npx" "$FAKE_BIN/node"

  # gradlew: 2000 lines, the APK, exit FAKE_GRADLE_STATUS (last line: the error)
  cat > "$REPO/frontend/android/gradlew" <<'EOF'
#!/usr/bin/env bash
echo "gradlew $*" >> "$CALLS"
for i in $(seq 1 2000); do echo "gradle line $i"; done
if [ "${FAKE_GRADLE_STATUS:-0}" != 0 ]; then
  echo "FAILURE: Build failed with an exception."
  exit "$FAKE_GRADLE_STATUS"
fi
mkdir -p app/build/outputs/apk/release
echo apk > app/build/outputs/apk/release/app-release.apk
EOF

  export ANDROID_KEYSTORE_BASE64 ANDROID_KEYSTORE_PASSWORD=p ANDROID_KEY_ALIAS=a
  export ANDROID_KEY_PASSWORD=p ENV_NAME=production
  ANDROID_KEYSTORE_BASE64=$(printf 'keystore' | base64)
}

@test "build-apk: Capacitor and Gradle output stays out of the log when they succeed" {
  run bash "$REPO/cicd/ci/build-apk.sh"

  assert_success
  [[ "$output" == *"npx cap sync android: ok"* ]]
  [[ "$output" == *"gradlew assembleRelease: ok"*"2000 righe di log non mostrate"* ]]
  if grep -q "gradle line\|capacitor line" <<< "$output"; then
    echo "tool output reached the log"; return 1
  fi
  [ "$(wc -l <<< "$output")" -lt 20 ]
  [ -f "$REPO/dist/boardgame-hub-v1.2.3.apk" ]
  called "gradlew assembleRelease --console=plain"
}

@test "build-apk: a failing Gradle shows the end of its output and stops the step" {
  export FAKE_GRADLE_STATUS=1 BUILD_LOG_TAIL=50

  run bash "$REPO/cicd/ci/build-apk.sh"

  [ "$status" -eq 1 ]
  [[ "$output" == *"ERRORE: gradlew assembleRelease non riuscito (uscita 1)"* ]]
  [[ "$output" == *"FAILURE: Build failed with an exception."* ]]
  [[ "$output" == *"gradle line 2000"* ]]
  # only the tail, not the whole output
  if grep -q "gradle line 1000$" <<< "$output"; then echo "the whole log was printed"; return 1; fi
  [ ! -e "$REPO/dist/boardgame-hub-v1.2.3.apk" ]
}

@test "build-apk: a failing Capacitor sync stops before Gradle" {
  export FAKE_NPX_STATUS=3

  run bash "$REPO/cicd/ci/build-apk.sh"

  [ "$status" -eq 3 ]
  [[ "$output" == *"ERRORE: npx cap sync android non riuscito (uscita 3)"* ]]
  [[ "$output" == *"capacitor line 500"* ]]
  if calls_log | grep -q "^gradlew"; then echo "Gradle ran after a failed sync"; return 1; fi
}

@test "build-apk: the keystore does not stay in /tmp" {
  run bash "$REPO/cicd/ci/build-apk.sh"

  assert_success
  [ ! -e /tmp/release.keystore ]
}
