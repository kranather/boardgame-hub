#!/usr/bin/env bash
# Bump SemVer in frontend/package.json, commit, tag, and push to origin.
# Bump logic: Conventional Commits since the last v* tag:
#   major  "!" before the colon in a subject (feat!: fix(api)!:), or a line
#          starting with BREAKING CHANGE: / BREAKING-CHANGE: in a message body;
#   minor  a feat subject;
#   patch  a fix, perf or refactor subject, and the default when nothing else
#          matches (every manual release trigger produces a new version).
# Only subjects count for feat/fix/...: a line in a body that looks like one
# does not. The rules are in commit-rules.sh, shared with release-notes.sh.
#
# prepare also writes the release notes (F8-16): .release-notes.md for the
# GitHub release, and a new section at the top of CHANGELOG.md, committed by
# publish together with the version.
#
#   bump-version.sh            both steps at once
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

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=cicd/commit-rules.sh
source "$SCRIPT_DIR/commit-rules.sh"

REPO_ROOT="$(git rev-parse --show-toplevel)"
cd "$REPO_ROOT"

BRANCH="${CI_COMMIT_BRANCH:-development}"

publish() {
  local version
  version=$(cat .release-version)
  git add frontend/package.json CHANGELOG.md
  git commit -m "chore(release): v${version}"
  git tag "v${version}"
  # One push for both: if it is refused, origin gets neither the commit nor
  # the tag (no commit of a version without its tag, or the opposite).
  git push --atomic origin "HEAD:refs/heads/${BRANCH}" "refs/tags/v${version}"
  echo "Published v${version} on ${BRANCH}"
}

if [ "$MODE" = publish ]; then
  publish
  exit 0
fi

# The version is calculated on the commit that will be released. If the branch
# moved since this run started (a re-run of an old pipeline), the push of the
# release commit would be refused only at the very end, after the deploy.
git fetch --quiet origin "$BRANCH"
if [ "$(git rev-parse HEAD)" != "$(git rev-parse FETCH_HEAD)" ]; then
  echo "ERRORE: HEAD ($(git rev-parse --short HEAD)) non è l'ultimo commit di origin/${BRANCH} ($(git rev-parse --short FETCH_HEAD))." >&2
  echo "Il branch è andato avanti dopo l'avvio di questa pipeline: riavviala sull'ultimo commit." >&2
  exit 1
fi

last_tag=$(git describe --tags --abbrev=0 --match 'v*' 2>/dev/null || echo "")

if [ -z "$last_tag" ]; then
  echo "No v* tag found: using the whole history as baseline."
  range="HEAD"
else
  echo "Last tag: $last_tag"
  range="${last_tag}..HEAD"
fi

subjects=$(git log --pretty=format:"%s" "$range")
bodies=$(git log --pretty=format:"%b" "$range")

bump="none"
if echo "$subjects" | grep -qE "$BREAKING_SUBJECT_RE"; then
  bump="major"
elif echo "$bodies" | grep -qE "$BREAKING_FOOTER_RE"; then
  bump="major"
elif echo "$subjects" | grep -qE "$MINOR_RE"; then
  bump="minor"
elif echo "$subjects" | grep -qE "$PATCH_RE"; then
  bump="patch"
fi

if [ "$bump" = "none" ]; then
  echo "No feat/fix/perf/refactor/breaking commit in range: falling back to patch."
  bump="patch"
fi

echo "Bump type: $bump"

# package.json is read and written with sed, not node: the bats step of the
# pipeline, which runs the tests of this script, uses an image without node.
version_re='[0-9]+\.[0-9]+\.[0-9]+'
current=$(sed -nE "s/^  \"version\": \"(${version_re})\".*/\1/p" frontend/package.json)
if [ -z "$current" ]; then
  echo "ERRORE: nessuna riga \"version\" (X.Y.Z) in frontend/package.json" >&2
  exit 1
fi
IFS='.' read -r MAJOR MINOR PATCH <<< "$current"

case "$bump" in
  major) MAJOR=$((MAJOR+1)); MINOR=0; PATCH=0 ;;
  minor) MINOR=$((MINOR+1)); PATCH=0 ;;
  patch) PATCH=$((PATCH+1)) ;;
esac

NEW_VERSION="${MAJOR}.${MINOR}.${PATCH}"
echo "Current version: $current"
echo "New version:     $NEW_VERSION"

sed -i -E "s/^(  \"version\": \")${version_re}(\")/\1${NEW_VERSION}\2/" frontend/package.json

# For the next steps (APK name, release) and for publish
echo "$NEW_VERSION" > .release-version

# Release notes (F8-16): the same commits as the version jump
release_date=${RELEASE_DATE:-$(date -u +%F)}
export RELEASE_DATE=$release_date
bash "$SCRIPT_DIR/release-notes.sh" "$last_tag" HEAD > .release-notes.md

section=$(mktemp)
trap 'rm -f "$section"' EXIT
{
  echo "## v${NEW_VERSION} — ${release_date}"
  echo
  bash "$SCRIPT_DIR/release-notes.sh" --heading-level 3 "$last_tag" HEAD
  echo
} > "$section"
if [ ! -f CHANGELOG.md ]; then
  {
    echo "# Changelog"
    echo
    echo "Una sezione per versione, la più recente in alto, scritta dalla pipeline al rilascio (cicd/release-notes.sh, docs/RELEASE.md)."
    echo
  } > CHANGELOG.md
fi
# The new section goes before the first "## v", i.e. after the heading and
# the introduction; at the end if there is no version yet.
awk -v section="$section" '
  !done && /^## v/ { while ((getline line < section) > 0) print line; done = 1 }
  { print }
  END { if (!done) while ((getline line < section) > 0) print line }
' CHANGELOG.md > CHANGELOG.md.new
mv CHANGELOG.md.new CHANGELOG.md

if [ "$MODE" = all ]; then
  publish
fi
echo "Bump complete: v${NEW_VERSION} ($MODE)"
