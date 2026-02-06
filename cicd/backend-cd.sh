#!/bin/bash
set -e

SERVICE_NAME=backend-coll
DEPLOY_PATH=/opt/boardgame-hub-coll/backend
SERVICE_FILE=/etc/systemd/system/${SERVICE_NAME}.service
PORT=8002
USER=boardgame-coll

echo "=== Backend CD started ==="

# 0 Check existance of deploy folder
echo "Ensuring deploy path exists"
if [ ! -d "$DEPLOY_PATH" ]; then
  sudo mkdir -p "$DEPLOY_PATH"
  sudo chown $USER:$USER "$DEPLOY_PATH"
fi

# 1️⃣ Stop servizio se esiste
if systemctl list-unit-files | grep -q "^${SERVICE_NAME}"; then
  echo "Stopping existing service"
  sudo systemctl stop "$SERVICE_NAME"
fi

# 2️⃣ Deploy codice
echo "Deploying backend files"
rsync -av --delete \
  --exclude '.git' \
  --exclude '__pycache__' \
  ./ "$DEPLOY_PATH"

# 3️⃣ Virtualenv
if [ ! -d "$DEPLOY_PATH/venv" ]; then
  echo "Creating virtualenv"
  python3 -m venv "$DEPLOY_PATH/venv"
fi

source "$DEPLOY_PATH/venv/bin/activate"
pip install --upgrade pip
pip install -r "$DEPLOY_PATH/requirements.txt"

# 4️⃣ Crea service se manca
if [ ! -f "$SERVICE_FILE" ]; then
  echo "Creating systemd service"
  sudo tee "$SERVICE_FILE" > /dev/null <<EOF
[Unit]
Description=Boardgame Hub Backend - Coll
After=network.target

[Service]
User=$USER
Group=$USER
WorkingDirectory=$DEPLOY_PATH
ExecStart=$DEPLOY_PATH/venv/bin/uvicorn src.main:app --host 0.0.0.0 --port $PORT
Restart=always
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
EOF

  sudo systemctl daemon-reload
  sudo systemctl enable "$SERVICE_NAME"
fi

# 5️⃣ Start servizio
echo "Starting service on port $PORT"
sudo systemctl start "$SERVICE_NAME"

echo "=== Backend CD finished ==="
