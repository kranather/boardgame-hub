#!/bin/sh
# First step of the production pipeline (.woodpecker/production.yaml).
# Production is published from main (docs/ENVIRONMENTS.md, Q15). Another
# branch only when the manual run sets DEPLOY_ANY_BRANCH=yes: it is deployed,
# but without a new version, APK or GitHub release.
set -eu

branch=${CI_COMMIT_BRANCH:-}
if [ -z "$branch" ]; then
  echo "ERRORE: CI_COMMIT_BRANCH non è impostata" >&2
  exit 1
fi

# The deploy steps refuse an unknown server key: better to know now than
# after the migrations (cicd/known_hosts).
host=${DEPLOY_HOST:-}
if [ -n "$host" ] && ! awk -v h="$host" '$1 == h { found = 1 } END { exit !found }' "$(dirname "$0")/../known_hosts"; then
  echo "ERRORE: $host non è in cicd/known_hosts: aggiungi la sua chiave host (docs/DEPLOYMENT.md)" >&2
  exit 1
fi

if [ "$branch" = main ]; then
  echo "Branch main: rilascio di produzione"
  exit 0
fi

if [ "${DEPLOY_ANY_BRANCH:-}" = yes ]; then
  echo "ATTENZIONE: deploy in produzione del branch $branch (DEPLOY_ANY_BRANCH=yes)."
  echo "Niente nuova versione, niente APK, niente release GitHub."
  exit 0
fi

echo "ERRORE: la produzione si pubblica da main, questo è il branch $branch." >&2
echo "Per pubblicarlo comunque, avvia la pipeline con la variabile DEPLOY_ANY_BRANCH=yes." >&2
exit 1
