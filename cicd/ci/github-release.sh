#!/usr/bin/env bash
# GitHub release for the tag created by bump-version.sh publish, with the
# release notes of .release-notes.md as its text (F8-16) and the APKs of
# dist/ attached (docs/RELEASE.md).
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
notes="$REPO_DIR/.release-notes.md"
if [ ! -s "$notes" ]; then
  echo "ERRORE: $notes manca o è vuoto: lo step version non l'ha scritto" >&2
  exit 1
fi

# The repository may have been renamed on GitHub while Woodpecker still has
# the old name in CI_REPO (F8-18). git push follows the redirect, but the REST
# API answers a POST to the old name with "301 Moved Permanently". So first ask
# GitHub the current name: a GET, which follows redirects (-L).
repo_info=$(curl -sSL \
  -H "Authorization: Bearer $GITHUB_TOKEN" \
  -H "Accept: application/vnd.github+json" \
  "https://api.github.com/repos/$CI_REPO")
# tr: jq on Windows (local runs of the tests) ends the line with CRLF
full_name=$(jq -r '.full_name // empty' <<< "$repo_info" | tr -d '\r')
if [ -z "$full_name" ]; then
  echo "ERRORE: GitHub non trova il repository $CI_REPO (nome cambiato e non raggiungibile, o token senza accesso):" >&2
  jq '.' <<< "$repo_info" >&2 || printf '%s\n' "$repo_info" >&2
  exit 1
fi
if [ "$full_name" != "$CI_REPO" ]; then
  echo "Nota: su GitHub il repository ora si chiama $full_name; Woodpecker usa ancora $CI_REPO (docs/RELEASE.md)"
fi
api="https://api.github.com/repos/$full_name"

# JSON built by jq, never by joining strings: quotes, backslashes and new
# lines of the commit messages cannot break the request
payload=$(jq -n --arg tag "$tag" --rawfile body "$notes" \
  '{tag_name: $tag, name: $tag, body: $body, draft: false, prerelease: false}')

response=$(curl -sS -X POST \
  -H "Authorization: Bearer $GITHUB_TOKEN" \
  -H "Accept: application/vnd.github+json" \
  "$api/releases" \
  -d "$payload")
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
