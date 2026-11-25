#!/bin/bash
set -euxo pipefail

SERVICE_NAME=boardgame-coll
# DEPLOY_PATH e SERVICE_FILE si sovrascrivono solo nei test (cicd/tests)
DEPLOY_PATH=${DEPLOY_PATH:-/opt/boardgame-hub-coll/backend}
SERVICE_FILE=${SERVICE_FILE:-/etc/systemd/system/${SERVICE_NAME}.service}
PORT=8002
USER=boardgame-coll

echo "===BACKEND Deploy systemd started ==="

# Stop del servizio se esiste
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

# Crea service se manca
if [ ! -f "$SERVICE_FILE" ]; then
  echo "Creating systemd service"
  sudo tee "$SERVICE_FILE" > /dev/null <<EOF
[Unit]
Description=Boardgame Hub Backend
After=network.target

[Service]
User=$USER
Group=$USER
WorkingDirectory=$DEPLOY_PATH
ExecStart=$DEPLOY_PATH/venv/bin/uvicorn server:app --host 0.0.0.0 --port $PORT
Restart=always
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
EOF

  sudo systemctl daemon-reload
  
fi

# Start del servizio
sudo systemctl start "$SERVICE_NAME"
sudo systemctl enable "$SERVICE_NAME"

echo "=== Deploy systemd finished ==="
