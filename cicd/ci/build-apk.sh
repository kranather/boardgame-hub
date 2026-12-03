#!/usr/bin/env bash
# Signed release APK from the React build of the frontend-build step
# (frontend/build and node_modules are already in the workspace: no second
# pnpm install / pnpm build, F8-10). docs/ANDROID.md.
#
# In: ANDROID_KEYSTORE_BASE64 ANDROID_KEYSTORE_PASSWORD ANDROID_KEY_ALIAS
#     ANDROID_KEY_PASSWORD (secrets), ENV_NAME, optional
#     ANDROID_APP_ID_SUFFIX / ANDROID_VERSION_NAME_SUFFIX (empty in production)
# Out: dist/boardgame-hub-v<version>[-<env>].apk
#
# Quiet on purpose (F8-17): the full output of Capacitor and Gradle goes to a
# file and is printed (its tail) only if a command fails. Thousands of log
# lines sent to Woodpecker while Gradle saturates the disk of CT 105 kept its
# SQLite database locked for tens of seconds: the lease of the run expired and
# the server killed the pipeline before "release".
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
REPO_DIR=$(cd "$SCRIPT_DIR/../.." && pwd)
# shellcheck source=cicd/ci/db-urls.sh
source "$SCRIPT_DIR/db-urls.sh"  # for require

require ANDROID_KEYSTORE_BASE64 ANDROID_KEYSTORE_PASSWORD ANDROID_KEY_ALIAS ANDROID_KEY_PASSWORD ENV_NAME

cd "$REPO_DIR/frontend"
if [ ! -f build/index.html ]; then
  echo "ERRORE: frontend/build non c'è: lo step frontend-build non è andato" >&2
  exit 1
fi

export ANDROID_KEYSTORE_FILE=/tmp/release.keystore
trap 'rm -f "$ANDROID_KEYSTORE_FILE" "${build_log:-}"' EXIT
printf '%s' "$ANDROID_KEYSTORE_BASE64" | base64 -d > "$ANDROID_KEYSTORE_FILE"

# quietly <label> <command...>: runs the command with its output in a file;
# prints one line on success, the last BUILD_LOG_TAIL (200) lines on failure
build_log=$(mktemp)
quietly() {
  local label=$1 start=$SECONDS
  shift
  echo "$label..."
  if "$@" > "$build_log" 2>&1; then
    echo "$label: ok ($((SECONDS - start)) s, $(wc -l < "$build_log") righe di log non mostrate)"
  else
    local status=$?
    echo "ERRORE: $label non riuscito (uscita $status). Ultime righe del log:" >&2
    tail -n "${BUILD_LOG_TAIL:-200}" "$build_log" >&2
    exit "$status"
  fi
}

quietly "npx cap sync android" npx cap sync android
cd android
chmod +x ./gradlew
quietly "gradlew assembleRelease" ./gradlew assembleRelease --console=plain

version=$(node -p "require('../package.json').version")
suffix=""
[ "$ENV_NAME" = production ] || suffix="-$ENV_NAME"
mkdir -p "$REPO_DIR/dist"
cp app/build/outputs/apk/release/app-release.apk "$REPO_DIR/dist/boardgame-hub-v${version}${suffix}.apk"
ls -lh "$REPO_DIR/dist/"
