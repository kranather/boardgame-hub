#!/usr/bin/env bash
# Bump SemVer in frontend/package.json, committa, tagga e pusha su origin.
# Logica di bump: Conventional Commits sui messaggi dall'ultimo tag v*.
# Se nessun commit implica un bump, applica un patch di default
# (ogni trigger manuale di release produce una nuova versione).
set -euo pipefail

REPO_ROOT="$(git rev-parse --show-toplevel)"
cd "$REPO_ROOT"

BRANCH="${DRONE_BRANCH:-development}"

last_tag=$(git describe --tags --abbrev=0 --match 'v*' 2>/dev/null || echo "")

if [ -z "$last_tag" ]; then
  echo "Nessun tag v* trovato: uso tutta la storia come baseline."
  range="HEAD"
else
  echo "Ultimo tag: $last_tag"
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
  echo "Nessun commit feat/fix/perf/refactor/breaking nel range: fallback a patch."
  bump="patch"
fi

echo "Tipo di bump: $bump"

current=$(node -p "require('./frontend/package.json').version")
IFS='.' read -r MAJOR MINOR PATCH <<< "$current"

case "$bump" in
  major) MAJOR=$((MAJOR+1)); MINOR=0; PATCH=0 ;;
  minor) MINOR=$((MINOR+1)); PATCH=0 ;;
  patch) PATCH=$((PATCH+1)) ;;
esac

NEW_VERSION="${MAJOR}.${MINOR}.${PATCH}"
echo "Versione corrente: $current"
echo "Nuova versione:    $NEW_VERSION"

node -e "const fs=require('fs'); const p=JSON.parse(fs.readFileSync('frontend/package.json','utf8')); p.version='$NEW_VERSION'; fs.writeFileSync('frontend/package.json', JSON.stringify(p, null, 2) + '\n');"

git add frontend/package.json
git commit -m "chore(release): v${NEW_VERSION} [skip ci]"
git tag "v${NEW_VERSION}"
git push origin "HEAD:${BRANCH}"
git push origin "v${NEW_VERSION}"

# Esporta per gli step successivi (Drone legge /drone/src/.release-version)
echo "$NEW_VERSION" > .release-version
echo "Bump completato: v${NEW_VERSION}"
