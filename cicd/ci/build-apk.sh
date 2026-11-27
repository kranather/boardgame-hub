#!/usr/bin/env bash
# Signed release APK from the React build of the frontend-build step
# (frontend/build and node_modules are already in the workspace: no second
# yarn install / yarn build, F8-10). docs/ANDROID.md.
#
# In: ANDROID_KEYSTORE_BASE64 ANDROID_KEYSTORE_PASSWORD ANDROID_KEY_ALIAS
#     ANDROID_KEY_PASSWORD (secrets), ENV_NAME, optional
#     ANDROID_APP_ID_SUFFIX / ANDROID_VERSION_NAME_SUFFIX (empty in production)
# Out: dist/boardgame-hub-v<version>[-<env>].apk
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
trap 'rm -f "$ANDROID_KEYSTORE_FILE"' EXIT
printf '%s' "$ANDROID_KEYSTORE_BASE64" | base64 -d > "$ANDROID_KEYSTORE_FILE"

npx cap sync android
cd android
chmod +x ./gradlew
./gradlew assembleRelease

version=$(node -p "require('../package.json').version")
suffix=""
[ "$ENV_NAME" = production ] || suffix="-$ENV_NAME"
mkdir -p "$REPO_DIR/dist"
cp app/build/outputs/apk/release/app-release.apk "$REPO_DIR/dist/boardgame-hub-v${version}${suffix}.apk"
ls -lh "$REPO_DIR/dist/"
