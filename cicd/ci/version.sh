#!/usr/bin/env bash
# Version steps of .woodpecker/production.yaml (main only):
#   bash cicd/ci/version.sh prepare   next version into package.json (no commit)
#   bash cicd/ci/version.sh publish   commit, tag and push it, at the end
# Git needs the token to fetch the tags and to push; the clone of Woodpecker
# may be shallow, and git describe needs the history up to the last tag.
#
# In: GITHUB_TOKEN (secret), CI_REPO, CI_COMMIT_BRANCH
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
REPO_DIR=$(cd "$SCRIPT_DIR/../.." && pwd)
# shellcheck source=cicd/ci/db-urls.sh
source "$SCRIPT_DIR/db-urls.sh"  # for require

[ "$#" -eq 1 ] || { echo "uso: $(basename "$0") prepare|publish" >&2; exit 2; }
require GITHUB_TOKEN CI_REPO CI_COMMIT_BRANCH

# The step has no `when` in the pipeline (the frontend build depends on it, and a
# dependency that is skipped is better not relied upon): outside main it does
# nothing, as before.
if [ "$CI_COMMIT_BRANCH" != main ]; then
  echo "version $1: branch $CI_COMMIT_BRANCH, not main: nothing to do"
  exit 0
fi

cd "$REPO_DIR"
git config user.name "Woodpecker CI"
git config user.email "woodpecker@kranather.eu"
git remote set-url origin "https://oauth2:${GITHUB_TOKEN}@github.com/${CI_REPO}.git"

if [ "$1" = prepare ]; then
  if [ "$(git rev-parse --is-shallow-repository)" = true ]; then
    git fetch --quiet --unshallow --tags origin
  else
    git fetch --quiet --tags origin
  fi
fi

bash cicd/bump-version.sh "$1"
