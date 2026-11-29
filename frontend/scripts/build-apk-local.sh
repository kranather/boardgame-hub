#!/usr/bin/env bash
# Build a signed testing APK locally with the same configuration produced
# by the Drone CI pipeline. Reads secrets from frontend/.env.local-build
# (which is gitignored — secrets never leave your machine).
#
# Usage:
#   yarn android:local              # build only
#   yarn android:local --install    # also adb install -r on the connected device
#
# The output APK is written to frontend/boardgame-hub-vX.Y.Z-testing-local.apk
# and is signed with the keystore you point to in .env.local-build, so it has
# the same SHA-1 + package as the CI release APK -> Google Sign-In will work
# without re-registering the device on Google Cloud Console.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
FRONTEND_DIR="$(dirname "$SCRIPT_DIR")"
cd "$FRONTEND_DIR"

ENV_LOCAL=".env.local-build"
if [ ! -f "$ENV_LOCAL" ]; then
  cat >&2 <<EOF
ERROR: $ENV_LOCAL not found in $(pwd).
Create it by copying the template:
  cp .env.local-build.example .env.local-build
Then edit it with your values (Google Web Client ID + keystore path + passwords).
EOF
  exit 1
fi

# Load .env.local-build into the environment.
set -a
# shellcheck disable=SC1090
source "$ENV_LOCAL"
set +a

required=(
  REACT_APP_BACKEND_URL
  REACT_APP_IMPORT_POLL_INTERVAL_MS
  REACT_APP_ENABLE_REGISTRATION
  REACT_APP_ENV
  REACT_APP_GOOGLE_CLIENT_ID_WEB
  ANDROID_APP_ID_SUFFIX
  ANDROID_VERSION_NAME_SUFFIX
  ANDROID_KEYSTORE_FILE
  ANDROID_KEYSTORE_PASSWORD
  ANDROID_KEY_ALIAS
  ANDROID_KEY_PASSWORD
)
# ANDROID_APP_ID_SUFFIX may legitimately be empty (production), so allow
# it explicitly with a sentinel "unset vs empty string" check.
for v in "${required[@]}"; do
  if [ -z "${!v+x}" ]; then
    echo "ERROR: $v is not set in $ENV_LOCAL" >&2
    exit 1
  fi
done

if [ ! -f "$ANDROID_KEYSTORE_FILE" ]; then
  echo "ERROR: keystore not found at $ANDROID_KEYSTORE_FILE" >&2
  exit 1
fi

# Backup the dev .env (with localhost:8000 etc.) and write the build one.
# The dev .env is restored when the script exits (success or failure).
ENV_BACKUP=""
if [ -f .env ]; then
  ENV_BACKUP=".env.local-build.bak.$$"
  cp .env "$ENV_BACKUP"
fi
restore_env() {
  if [ -n "$ENV_BACKUP" ] && [ -f "$ENV_BACKUP" ]; then
    mv "$ENV_BACKUP" .env
  fi
}
trap restore_env EXIT

cat > .env <<EOF
REACT_APP_BACKEND_URL=$REACT_APP_BACKEND_URL
REACT_APP_IMPORT_POLL_INTERVAL_MS=$REACT_APP_IMPORT_POLL_INTERVAL_MS
REACT_APP_ENABLE_REGISTRATION=$REACT_APP_ENABLE_REGISTRATION
REACT_APP_ENV=$REACT_APP_ENV
REACT_APP_GOOGLE_CLIENT_ID_WEB=$REACT_APP_GOOGLE_CLIENT_ID_WEB
EOF

echo ""
echo "==> [1/4] Building React (production)..."
CI=false DISABLE_ESLINT_PLUGIN=true yarn build

echo ""
echo "==> [2/4] cap sync android..."
npx cap sync android

echo ""
echo "==> [3/4] gradlew assembleRelease..."
pushd android > /dev/null
chmod +x ./gradlew
./gradlew assembleRelease
popd > /dev/null

VERSION=$(node -p "require('./package.json').version")
APK_SRC="android/app/build/outputs/apk/release/app-release.apk"
APK_DST="boardgame-hub-v${VERSION}-${REACT_APP_ENV}-local.apk"
cp "$APK_SRC" "$APK_DST"
APK_ABS="$(cd "$(dirname "$APK_DST")" && pwd)/$(basename "$APK_DST")"

echo ""
echo "==> [4/4] APK ready:"
echo "    $APK_ABS"
ls -lh "$APK_DST"

if [[ "${1:-}" == "--install" ]]; then
  echo ""
  echo "==> Installing on connected device..."
  if ! command -v adb >/dev/null 2>&1; then
    echo "ERROR: adb not found in PATH. Install android-tools-adb or use Android Studio's adb." >&2
    exit 1
  fi
  if ! adb devices | grep -qE "device$"; then
    echo "ERROR: no device connected. Run 'adb devices' to check, then retry." >&2
    exit 1
  fi
  adb install -r "$APK_ABS"
  echo ""
  echo "Installed. Launch the app and connect Chrome DevTools to debug:"
  echo "  -> chrome://inspect"
fi
