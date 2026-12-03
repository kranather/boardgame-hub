#!/usr/bin/env bash
# Scorciatoia: equivalente a `pnpm android:dev`.
# Genera un APK di debug in android/app/build/outputs/apk/debug/app-debug.apk
set -e
cd "$(dirname "$0")"
pnpm android:dev
