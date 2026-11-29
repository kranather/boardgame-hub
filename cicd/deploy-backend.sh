#!/bin/bash
# Deploy del backend sul server: venv, dipendenze, unit systemd, riavvio,
# controllo di salute. I file (codice o .pyc, requirements.txt, .env) devono
# essere già nella cartella. BIND_HOST (facoltativa): vedi deploy-lib.sh.
#
# Si esegue dalla cartella degli strumenti sul server, dove la pipeline (o chi
# distribuisce a mano) copia deploy-backend.sh, deploy-lib.sh e systemd/:
#   bash /opt/<ambiente>/deploy/backend/deploy-backend.sh <servizio> <cartella> <porta> <utente>
# Ambienti e comandi esatti in docs/DEPLOYMENT.md.
set -euxo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=cicd/deploy-lib.sh
source "$SCRIPT_DIR/deploy-lib.sh"

# La versione della CI (immagine python:3.12.x): la pipeline compila i .pyc con
# questa versione, e i test girano con questa.
REQUIRED_PYTHON=3.12

parse_args "$@"
parse_bind_host
echo "=== Deploy backend $SERVICE_NAME started ==="

cd "$DEPLOY_PATH"

# Controlli prima di fermare il servizio: se falliscono, resta attivo.
# Il .env contiene password del DB, JWT_SECRET e chiavi Google: solo il proprietario.
chmod 600 .env
server_python=$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')
if [ "$server_python" != "$REQUIRED_PYTHON" ]; then
  echo "ERRORE: python3 sul server è $server_python, serve $REQUIRED_PYTHON (versione con cui la CI compila i .pyc)" >&2
  exit 1
fi

stop_if_installed

python3 -m venv venv
# shellcheck source=/dev/null  # il venv viene creato a runtime
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

install_unit backend.service "@BIND_HOST@=$BIND_HOST"
restart_service
wait_healthy "http://127.0.0.1:$PORT/api/health"

echo "=== Deploy backend $SERVICE_NAME finished ==="
