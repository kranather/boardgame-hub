#!/bin/bash
set -e
echo "=== Backend CI Started ==="

pwd

cd backend

# 1️⃣ Creazione virtualenv
python -m venv "$VENV_PATH"
# shellcheck source=/dev/null  # il venv viene creato a runtime
source "$VENV_PATH/bin/activate"

# 2️⃣ Aggiornamento pip
pip install --upgrade pip

# 3️⃣ Installazione requirements
pip install -r requirements.txt

# 4️⃣ Check minimal import FastAPI
python - <<EOF
import fastapi
print("FastAPI import OK")
EOF

echo "=== Backend CI Finished ==="
