#!/bin/bash
# Deploy del backend sul server: venv, dipendenze, unit systemd, avvio.
# I file (.pyc, requirements.txt, .env) devono essere già nella cartella.
#
# Uso, dal runner o dal PC:
#   ssh <utente>@<server> "bash -s" -- <servizio> <cartella> <porta> <utente> < cicd/deploy-backend.sh
# Ambienti in docs/DEPLOYMENT.md (testing: Drone; coll: a mano).
set -euxo pipefail

usage() {
  echo "uso: deploy-backend.sh <servizio> <cartella> <porta> <utente>" >&2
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

echo "=== Deploy backend $SERVICE_NAME started ==="

# Stop del servizio se esiste (nome completo: boardgame non è boardgame-frontend)
if systemctl list-unit-files | grep -q "^${SERVICE_NAME}\.service[[:space:]]"; then
  echo "Stopping existing service"
  sudo systemctl stop "$SERVICE_NAME"
fi

cd "$DEPLOY_PATH"
# Il .env contiene password del DB, JWT_SECRET e chiavi Google: solo il proprietario
chmod 600 .env
python3 -m venv venv
# shellcheck source=/dev/null  # il venv viene creato a runtime
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# Crea la unit se manca
if [ ! -f "$SERVICE_FILE" ]; then
  echo "Creating systemd service"
  sudo tee "$SERVICE_FILE" > /dev/null <<EOF
[Unit]
Description=Boardgame Hub Backend
After=network.target

[Service]
User=$SERVICE_USER
Group=$SERVICE_USER
WorkingDirectory=$DEPLOY_PATH
ExecStart=$DEPLOY_PATH/venv/bin/uvicorn server:app --host 0.0.0.0 --port $PORT
Restart=always
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
EOF
  sudo systemctl daemon-reload
fi

sudo systemctl start "$SERVICE_NAME"
sudo systemctl enable "$SERVICE_NAME"

echo "=== Deploy backend $SERVICE_NAME finished ==="
