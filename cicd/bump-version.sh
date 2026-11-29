#!/usr/bin/env bash
# Bump SemVer in frontend/package.json, commit, tag, and push to origin.
# Bump logic: Conventional Commits on messages since the last v* tag.
# If no commit implies a bump, a patch is applied by default
# (every manual release trigger produces a new version).
#
#   bump-version.sh            both steps at once (Drone)
#   bump-version.sh prepare    new version in package.json and .release-version,
#                              no commit: the build uses it
#   bump-version.sh publish    commit, tag and push the prepared version: last
#                              step of the Woodpecker pipeline, so a failed
#                              deploy leaves no tag (F8-09)
set -euo pipefail

MODE=${1:-all}
case "$MODE" in
  all|prepare|publish) ;;
  *) echo "uso: $(basename "$0") [prepare|publish]" >&2; exit 2 ;;
esac

REPO_ROOT="$(git rev-parse --show-toplevel)"
cd "$REPO_ROOT"

BRANCH="${CI_COMMIT_BRANCH:-${DRONE_BRANCH:-development}}"

publish() {
  local version
  version=$(cat .release-version)
  git add frontend/package.json
  git commit -m "chore(release): v${version}"
  git tag "v${version}"
  git push origin "HEAD:${BRANCH}"
  git push origin "v${version}"
  echo "Published v${version} on ${BRANCH}"
}

if [ "$MODE" = publish ]; then
  publish
  exit 0
fi

last_tag=$(git describe --tags --abbrev=0 --match 'v*' 2>/dev/null || echo "")

if [ -z "$last_tag" ]; then
  echo "No v* tag found: using the whole history as baseline."
  range="HEAD"
else
  echo "Last tag: $last_tag"
  range="${last_tag}..HEAD"
fi

commits=$(git log --pretty=format:"%s%n%b%n---END---" "$range" || true)

bump="none"
if echo "$commits" | grep -qE "^[a-z]+(\([a-z0-9._/-]+\))?!:"; then
  bump="major"
elif echo "$commits" | grep -q "BREAKING CHANGE"; then
  bump="major"
elif echo "$commits" | grep -qE "^feat(\([a-z0-9._/-]+\))?:"; then
  bump="minor"
elif echo "$commits" | grep -qE "^(fix|perf|refactor)(\([a-z0-9._/-]+\))?:"; then
  bump="patch"
fi

if [ "$bump" = "none" ]; then
  echo "No feat/fix/perf/refactor/breaking commit in range: falling back to patch."
  bump="patch"
fi

echo "Bump type: $bump"

current=$(node -p "require('./frontend/package.json').version")
IFS='.' read -r MAJOR MINOR PATCH <<< "$current"

case "$bump" in
  major) MAJOR=$((MAJOR+1)); MINOR=0; PATCH=0 ;;
  minor) MINOR=$((MINOR+1)); PATCH=0 ;;
  patch) PATCH=$((PATCH+1)) ;;
esac

NEW_VERSION="${MAJOR}.${MINOR}.${PATCH}"
echo "Current version: $current"
echo "New version:     $NEW_VERSION"

node -e "const fs=require('fs'); const p=JSON.parse(fs.readFileSync('frontend/package.json','utf8')); p.version='$NEW_VERSION'; fs.writeFileSync('frontend/package.json', JSON.stringify(p, null, 2) + '\n');"

# For the next steps (APK name, release) and for publish
echo "$NEW_VERSION" > .release-version

if [ "$MODE" = all ]; then
  publish
fi
echo "Bump complete: v${NEW_VERSION} ($MODE)"
