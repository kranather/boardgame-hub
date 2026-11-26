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
