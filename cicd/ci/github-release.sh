#!/usr/bin/env bash
# GitHub release for the tag created by bump-version.sh publish, with the
# APKs of dist/ attached (docs/RELEASE.md).
#
# In: GITHUB_TOKEN (secret), CI_REPO (owner/name, set by Woodpecker)
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
REPO_DIR=$(cd "$SCRIPT_DIR/../.." && pwd)
# shellcheck source=cicd/ci/db-urls.sh
source "$SCRIPT_DIR/db-urls.sh"  # for require

require GITHUB_TOKEN CI_REPO
version=$(cat "$REPO_DIR/.release-version")
tag="v$version"
api="https://api.github.com/repos/$CI_REPO"

response=$(curl -sS -X POST \
  -H "Authorization: Bearer $GITHUB_TOKEN" \
  -H "Accept: application/vnd.github+json" \
  "$api/releases" \
  -d "{\"tag_name\":\"$tag\",\"name\":\"$tag\",\"draft\":false,\"prerelease\":false}")
upload_url=$(jq -r '.upload_url' <<< "$response" | sed 's/{?.*}//')
if [ "$upload_url" = "null" ] || [ -z "$upload_url" ]; then
  echo "ERRORE: release $tag non creata:" >&2
  jq '.' <<< "$response" >&2
  exit 1
fi

shopt -s nullglob
for apk in "$REPO_DIR"/dist/*.apk; do
  name=$(basename "$apk")
  echo "Upload $name"
  curl -sS -X POST \
    -H "Authorization: Bearer $GITHUB_TOKEN" \
    -H "Content-Type: application/vnd.android.package-archive" \
    "$upload_url?name=$name" \
    --data-binary @"$apk" | jq -r '.browser_download_url'
done
