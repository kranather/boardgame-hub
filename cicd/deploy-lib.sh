# shellcheck shell=bash
# Funzioni comuni a deploy-backend.sh e deploy-frontend.sh (F8-03, F8-04).
# Viene copiato sul server insieme agli script e ai modelli in systemd/:
#   /opt/<ambiente>/deploy/<componente>/{deploy-<componente>.sh,deploy-lib.sh,systemd/}
# La unit generata resta accanto agli script (<servizio>.service): è il file
# che sudoers permette di installare (cicd/sudoers/boardgame-hub).

usage() {
  echo "uso: $(basename "$0") <servizio> <cartella> <porta> <utente>" >&2
  exit 2
}

# parse_args "$@": imposta SERVICE_NAME, DEPLOY_PATH, PORT, SERVICE_USER,
# SERVICE_FILE. I valori finiscono nella unit systemd e nei comandi sudo:
# niente spazi o caratteri speciali.
parse_args() {
  [ "$#" -eq 4 ] || usage
  SERVICE_NAME=$1
  DEPLOY_PATH=$2
  PORT=$3
  SERVICE_USER=$4
  [[ "$SERVICE_NAME" =~ ^[a-z][a-z0-9-]*$ ]] || usage
  [[ "$DEPLOY_PATH" =~ ^/[A-Za-z0-9._/-]+$ ]] || usage
  [[ "$PORT" =~ ^[0-9]+$ ]] || usage
  [[ "$SERVICE_USER" =~ ^[a-z][a-z0-9-]*$ ]] || usage
  # SERVICE_FILE si sovrascrive solo nei test (cicd/tests)
  SERVICE_FILE=${SERVICE_FILE:-/etc/systemd/system/${SERVICE_NAME}.service}
}

# Ferma il servizio se la unit è installata. Nome completo: "boardgame" non
# deve trovare boardgame-frontend.service (F8-01).
stop_if_installed() {
  if systemctl list-unit-files | grep -q "^${SERVICE_NAME}\.service[[:space:]]"; then
    echo "Stopping existing service"
    sudo systemctl stop "$SERVICE_NAME"
  fi
}

# install_unit <modello> [@CHIAVE@=valore ...]: genera la unit dal modello
# in systemd/ e la installa A OGNI DEPLOY, così una modifica al modello
# arriva sempre sul server (prima la unit veniva creata solo se mancava).
install_unit() {
  local template="$SCRIPT_DIR/systemd/$1"
  local rendered="$SCRIPT_DIR/${SERVICE_NAME}.service"
  shift
  local args=(
    -e "s|@SERVICE_NAME@|${SERVICE_NAME}|g"
    -e "s|@SERVICE_USER@|${SERVICE_USER}|g"
    -e "s|@DEPLOY_PATH@|${DEPLOY_PATH}|g"
    -e "s|@PORT@|${PORT}|g"
  )
  local pair
  for pair in "$@"; do
    args+=(-e "s|${pair%%=*}|${pair#*=}|g")
  done
  sed "${args[@]}" "$template" > "$rendered"
  if grep -q '@[A-Z_]*@' "$rendered"; then
    echo "ERRORE: segnaposto non sostituiti in $rendered" >&2
    exit 1
  fi
  sudo install -m 644 "$rendered" "$SERVICE_FILE"
  sudo systemctl daemon-reload
}

# Avvia il servizio, o lo riavvia se era già attivo, e lo abilita al boot.
restart_service() {
  sudo systemctl enable "$SERVICE_NAME"
  sudo systemctl restart "$SERVICE_NAME"
}

# BIND_HOST (variabile d'ambiente, facoltativa): indirizzo su cui ascolta
# uvicorn. 0.0.0.0 dove il backend è raggiunto direttamente da un'altra
# macchina (la VM 104, spenta: default da rivedere in F9-05); 127.0.0.1 dietro nginx sulla stessa macchina
# (CT 170, F9-03): così il backend non è raggiungibile dalla LAN.
parse_bind_host() {
  BIND_HOST=${BIND_HOST:-0.0.0.0}
  if [[ ! "$BIND_HOST" =~ ^(0\.0\.0\.0|127\.0\.0\.1)$ ]]; then
    echo "ERRORE: BIND_HOST deve essere 0.0.0.0 o 127.0.0.1, non '$BIND_HOST'" >&2
    exit 2
  fi
}

# wait_healthy <url> [opzioni curl...]: dopo un riavvio, aspetta che <url>
# risponda 2xx (F8-05). Fallisce dopo HEALTH_ATTEMPTS tentativi (15) a
# HEALTH_INTERVAL secondi (2): il deploy diventa rosso invece di finire
# "verde" con il servizio fermo.
wait_healthy() {
  local url=$1 attempt
  shift
  for attempt in $(seq 1 "${HEALTH_ATTEMPTS:-15}"); do
    if curl -fsS -o /dev/null --max-time 5 "$@" "$url"; then
      echo "OK: $url risponde (tentativo $attempt)"
      return 0
    fi
    sleep "${HEALTH_INTERVAL:-2}"
  done
  echo "ERRORE: $url non risponde dopo ${HEALTH_ATTEMPTS:-15} tentativi" >&2
  return 1
}
