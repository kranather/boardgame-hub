#!/bin/bash
# Deploy del sito nginx (CT 170, F9-03): frontend statico e proxy verso il
# backend. La build React deve essere già in <cartella_frontend> (rsync della
# pipeline); qui si genera la configurazione da nginx/site.conf, la si
# installa, la si controlla con nginx -t e si ricarica nginx.
#
# Si esegue dalla cartella degli strumenti sul server, dove la pipeline copia
# deploy-nginx.sh, deploy-lib.sh e nginx/:
#   bash /opt/<ambiente>/deploy/nginx/deploy-nginx.sh <sito> <cartella_frontend> <porta_backend> <host_app> <host_api> <ip_proxy>
# <ip_proxy>: l'indirizzo del reverse proxy (Nginx Proxy Manager) a cui nginx
# crede quando dice chi è l'utente (CF-Connecting-IP, F8-13).
set -euxo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=cicd/deploy-lib.sh
source "$SCRIPT_DIR/deploy-lib.sh"

usage() {
  echo "uso: $(basename "$0") <sito> <cartella_frontend> <porta_backend> <host_app> <host_api> <ip_proxy>" >&2
  exit 2
}

[ "$#" -eq 6 ] || usage
SITE=$1
FRONTEND_PATH=$2
BACKEND_PORT=$3
APP_HOST=$4
API_HOST=$5
TRUSTED_PROXY=$6
# finiscono nella configurazione di nginx e nei comandi sudo
[[ "$SITE" =~ ^[a-z][a-z0-9-]*$ ]] || usage
[[ "$FRONTEND_PATH" =~ ^/[A-Za-z0-9._/-]+$ ]] || usage
[[ "$BACKEND_PORT" =~ ^[0-9]+$ ]] || usage
[[ "$APP_HOST" =~ ^[a-z0-9][a-z0-9.-]*$ ]] || usage
[[ "$API_HOST" =~ ^[a-z0-9][a-z0-9.-]*$ ]] || usage
# un solo indirizzo IPv4: niente reti, che darebbero fiducia a più macchine
[[ "$TRUSTED_PROXY" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]] || usage
# NGINX_CONF si sovrascrive solo nei test (cicd/tests)
NGINX_CONF=${NGINX_CONF:-/etc/nginx/sites-enabled/${SITE}.conf}

echo "=== Deploy nginx $SITE started ==="

# Prima di toccare nginx: la build deve esserci, altrimenti il sito
# servirebbe una cartella vuota.
if [ ! -f "$FRONTEND_PATH/index.html" ]; then
  echo "ERRORE: $FRONTEND_PATH/index.html non c'è: la build del frontend non è stata copiata" >&2
  exit 1
fi

# I due file stanno nella cartella degli strumenti con nomi fissi: sono quelli
# che sudoers permette di installare (cicd/sudoers/boardgame-hub).
rendered="$SCRIPT_DIR/${SITE}.conf"
previous="$SCRIPT_DIR/${SITE}.conf.previous"

sed -e "s|@APP_HOST@|${APP_HOST}|g" \
    -e "s|@API_HOST@|${API_HOST}|g" \
    -e "s|@FRONTEND_PATH@|${FRONTEND_PATH}|g" \
    -e "s|@BACKEND_PORT@|${BACKEND_PORT}|g" \
    -e "s|@TRUSTED_PROXY@|${TRUSTED_PROXY}|g" \
    "$SCRIPT_DIR/nginx/site.conf" > "$rendered"
if grep -q '@[A-Z_]*@' "$rendered"; then
  echo "ERRORE: segnaposto non sostituiti in $rendered" >&2
  exit 1
fi

# Copia della configurazione in uso, per tornare indietro se quella nuova non
# passa nginx -t. Al primo deploy non c'è: la "precedente" è un file vuoto.
if [ -f "$NGINX_CONF" ]; then
  cp "$NGINX_CONF" "$previous"
else
  echo "# nessun sito prima del primo deploy" > "$previous"
fi

sudo install -m 644 "$rendered" "$NGINX_CONF"
if ! sudo nginx -t; then
  echo "ERRORE: configurazione nginx non valida, ripristino la precedente" >&2
  sudo install -m 644 "$previous" "$NGINX_CONF"
  exit 1
fi
sudo systemctl reload nginx

# Il sito e l'API rispondono attraverso nginx, con i nomi pubblici.
wait_healthy "http://127.0.0.1/" -H "Host: $APP_HOST"
wait_healthy "http://127.0.0.1/api/health" -H "Host: $API_HOST"

echo "=== Deploy nginx $SITE finished ==="
