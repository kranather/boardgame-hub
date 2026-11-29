#!/usr/bin/env bash
# The remote commands are built here on purpose, with the validated values
# of this step: nothing of the server's environment is used.
# shellcheck disable=SC2029
# Deploy steps of .woodpecker/production.yaml: copy to the server, then run
# the deploy script there (deploy-backend.sh or deploy-nginx.sh).
#
#   bash cicd/ci/remote-deploy.sh backend    code + .env, venv, unit, restart
#   bash cicd/ci/remote-deploy.sh frontend   React build + nginx site
#
# In: DEPLOY_HOST DEPLOY_USER SSH_KEY DEPLOY_ROOT SERVICE_NAME BACKEND_PORT
#     backend:  BIND_HOST, plus everything write-backend-env.sh needs
#     frontend: NGINX_SITE APP_HOST API_HOST TRUSTED_PROXY
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
REPO_DIR=$(cd "$SCRIPT_DIR/../.." && pwd)
# shellcheck source=cicd/ci/db-urls.sh
source "$SCRIPT_DIR/db-urls.sh"
# shellcheck source=cicd/ci/ssh-setup.sh
source "$SCRIPT_DIR/ssh-setup.sh"

[ "$#" -eq 1 ] || { echo "uso: $(basename "$0") backend|frontend" >&2; exit 2; }
component=$1

require DEPLOY_ROOT SERVICE_NAME BACKEND_PORT
ssh_setup "$REPO_DIR"
cd "$REPO_DIR"

case "$component" in
  backend)
    tools="$DEPLOY_ROOT/deploy/backend"
    app="$DEPLOY_ROOT/backend"
    env_file=$(mktemp)
    trap 'rm -f "$env_file"' EXIT
    bash "$SCRIPT_DIR/write-backend-env.sh" "$env_file"

    ssh "$DEPLOY_HOST" "mkdir -p $app $tools"
    # Source code, not .pyc. venv/ and .env stay on the server: excluded
    # files are not deleted by --delete.
    rsync -rlptz --delete \
      --exclude 'venv/' --exclude '__pycache__/' --exclude 'tests/' --exclude '.env' \
      backend/ "$DEPLOY_HOST:$app/"
    rsync -tz --chmod=F600 "$env_file" "$DEPLOY_HOST:$app/.env"
    rsync -rlptz --delete \
      cicd/deploy-backend.sh cicd/deploy-lib.sh cicd/systemd "$DEPLOY_HOST:$tools/"
    ssh "$DEPLOY_HOST" "BIND_HOST=${BIND_HOST:-127.0.0.1} bash $tools/deploy-backend.sh $SERVICE_NAME $app $BACKEND_PORT $DEPLOY_USER"
    ;;
  frontend)
    require NGINX_SITE APP_HOST API_HOST TRUSTED_PROXY
    tools="$DEPLOY_ROOT/deploy/nginx"
    site="$DEPLOY_ROOT/frontend"
    if [ ! -f frontend/build/index.html ]; then
      echo "ERRORE: frontend/build/index.html non c'è: lo step frontend-build non è andato" >&2
      exit 1
    fi

    ssh "$DEPLOY_HOST" "mkdir -p $site $tools"
    rsync -rlptz --delete frontend/build/ "$DEPLOY_HOST:$site/"
    rsync -rlptz cicd/deploy-nginx.sh cicd/deploy-lib.sh cicd/nginx "$DEPLOY_HOST:$tools/"
    ssh "$DEPLOY_HOST" "bash $tools/deploy-nginx.sh $NGINX_SITE $site $BACKEND_PORT $APP_HOST $API_HOST $TRUSTED_PROXY"
    ;;
  *)
    echo "uso: $(basename "$0") backend|frontend" >&2
    exit 2
    ;;
esac
