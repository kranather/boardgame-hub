#!/usr/bin/env bash
# Scorciatoia: equivalente a `yarn android:dev`.
# Genera un APK di debug in android/app/build/outputs/apk/debug/app-debug.apk
set -e
cd "$(dirname "$0")"
yarn android:dev
