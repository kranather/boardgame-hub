#!/bin/bash
set -euxo pipefail

SERVICE_NAME=boardgame-coll-frontend
# DEPLOY_PATH e SERVICE_FILE si sovrascrivono solo nei test (cicd/tests)
DEPLOY_PATH=${DEPLOY_PATH:-/opt/boardgame-hub-coll/frontend}
SERVICE_FILE=${SERVICE_FILE:-/etc/systemd/system/${SERVICE_NAME}.service}
PORT=3001
USER=boardgame-coll
NPX_PATH=/usr/bin/npx

echo "===FRONTEND Deploy systemd started ==="

# Stop del servizio se esiste
if systemctl list-unit-files | grep -q "^${SERVICE_NAME}\.service[[:space:]]"; then
  echo "Stopping existing service"
  sudo systemctl stop "$SERVICE_NAME"
fi

cd "$DEPLOY_PATH"
# python3 -m venv venv
# source venv/bin/activate
# pip install --upgrade pip
# pip install -r requirements.txt

# Crea service se manca
if [ ! -f "$SERVICE_FILE" ]; then
  echo "Creating systemd service"
  sudo tee "$SERVICE_FILE" > /dev/null <<EOF
[Unit]
Description=Boardgame Hub Frontend
After=network.target

[Service]
User=$USER
Group=$USER
WorkingDirectory=$DEPLOY_PATH
ExecStart=$NPX_PATH serve -s . -l $PORT
Restart=always

[Install]
WantedBy=multi-user.target
EOF

  sudo systemctl daemon-reload
  
fi

# Start del servizio
sudo systemctl start "$SERVICE_NAME"
sudo systemctl enable "$SERVICE_NAME"

echo "=== Deploy systemd finished ==="
