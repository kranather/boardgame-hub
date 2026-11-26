#!/bin/bash
# Deploy del frontend sul server: serve con versione fissata, unit systemd,
# riavvio. La build deve essere già nella cartella (rsync).
#
# Si esegue dalla cartella degli strumenti sul server, dove la pipeline (o chi
# distribuisce a mano) copia deploy-frontend.sh, deploy-lib.sh e systemd/:
#   bash /opt/<ambiente>/deploy/frontend/deploy-frontend.sh <servizio> <cartella> <porta> <utente>
# Ambienti e comandi esatti in docs/DEPLOYMENT.md.
set -euxo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=cicd/deploy-lib.sh
source "$SCRIPT_DIR/deploy-lib.sh"

# Per aggiornare serve basta cambiare il numero: la nuova versione viene
# installata in una cartella sua al deploy successivo.
SERVE_VERSION=14.2.4

parse_args "$@"
echo "=== Deploy frontend $SERVICE_NAME started ==="

cd "$DEPLOY_PATH"

# Il servizio continua a girare finché la unit nuova non è installata.
SERVE_DIR="$SCRIPT_DIR/serve-$SERVE_VERSION"
SERVE_BIN="$SERVE_DIR/node_modules/.bin/serve"
if [ ! -x "$SERVE_BIN" ]; then
  npm install --prefix "$SERVE_DIR" --no-audit --no-fund "serve@$SERVE_VERSION"
fi

install_unit frontend.service "@SERVE_BIN@=$SERVE_BIN"
restart_service

echo "=== Deploy frontend $SERVICE_NAME finished ==="
