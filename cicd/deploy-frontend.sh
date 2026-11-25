#!/bin/bash
# Deploy del frontend sul server: unit systemd che serve la build statica.
# La build deve essere già nella cartella (rsync).
#
# Uso, dal runner o dal PC:
#   ssh <utente>@<server> "bash -s" -- <servizio> <cartella> <porta> <utente> < cicd/deploy-frontend.sh
# Ambienti in docs/DEPLOYMENT.md (testing: Drone; coll: a mano).
set -euxo pipefail

usage() {
  echo "uso: deploy-frontend.sh <servizio> <cartella> <porta> <utente>" >&2
  exit 2
}

[ "$#" -eq 4 ] || usage
SERVICE_NAME=$1
DEPLOY_PATH=$2
PORT=$3
SERVICE_USER=$4

# I valori finiscono nella unit systemd e nei comandi sudo: niente spazi o
# caratteri speciali.
[[ "$SERVICE_NAME" =~ ^[a-z][a-z0-9-]*$ ]] || usage
[[ "$DEPLOY_PATH" =~ ^/[A-Za-z0-9._/-]+$ ]] || usage
[[ "$PORT" =~ ^[0-9]+$ ]] || usage
[[ "$SERVICE_USER" =~ ^[a-z][a-z0-9-]*$ ]] || usage

# SERVICE_FILE si sovrascrive solo nei test (cicd/tests)
SERVICE_FILE=${SERVICE_FILE:-/etc/systemd/system/${SERVICE_NAME}.service}
NPX_PATH=/usr/bin/npx

echo "=== Deploy frontend $SERVICE_NAME started ==="

# Stop del servizio se esiste (nome completo: boardgame-coll non è boardgame-coll-frontend)
if systemctl list-unit-files | grep -q "^${SERVICE_NAME}\.service[[:space:]]"; then
  echo "Stopping existing service"
  sudo systemctl stop "$SERVICE_NAME"
fi

cd "$DEPLOY_PATH"

# Crea la unit se manca. serve -s rimanda a index.html le route di React.
if [ ! -f "$SERVICE_FILE" ]; then
  echo "Creating systemd service"
  sudo tee "$SERVICE_FILE" > /dev/null <<EOF
[Unit]
Description=Boardgame Hub Frontend
After=network.target

[Service]
User=$SERVICE_USER
Group=$SERVICE_USER
WorkingDirectory=$DEPLOY_PATH
ExecStart=$NPX_PATH serve -s . -l $PORT
Restart=always

[Install]
WantedBy=multi-user.target
EOF
  sudo systemctl daemon-reload
fi

sudo systemctl start "$SERVICE_NAME"
sudo systemctl enable "$SERVICE_NAME"

echo "=== Deploy frontend $SERVICE_NAME finished ==="
