# shellcheck shell=bash
# Sourced by remote-deploy.sh: SSH towards the deploy server WITH host key
# checking. The server key is in cicd/known_hosts (public, reviewed in the
# repository); StrictHostKeyChecking=yes refuses any other key, so a machine
# impersonating the server in the LAN gets nothing (F8-08). No ssh-keyscan:
# it accepts whatever key it is shown.
#
# In: DEPLOY_HOST DEPLOY_USER SSH_KEY (secret SSH_KEY_DEPLOY)

ssh_setup() {
  local repo_dir=$1
  local known_hosts="$repo_dir/cicd/known_hosts"

  require DEPLOY_HOST DEPLOY_USER SSH_KEY || return 1
  if ! awk -v h="$DEPLOY_HOST" '$1 == h { found = 1 } END { exit !found }' "$known_hosts"; then
    echo "ERRORE: $DEPLOY_HOST non è in cicd/known_hosts: aggiungi la sua chiave host (docs/DEPLOYMENT.md)" >&2
    return 1
  fi

  mkdir -p ~/.ssh
  chmod 700 ~/.ssh
  # Windows line endings, if the secret was pasted from Windows, break the key
  printf '%s\n' "$SSH_KEY" | tr -d '\r' > ~/.ssh/id_deploy
  chmod 600 ~/.ssh/id_deploy
  cat > ~/.ssh/config <<EOF
Host $DEPLOY_HOST
    User $DEPLOY_USER
    IdentityFile ~/.ssh/id_deploy
    IdentitiesOnly yes
    UserKnownHostsFile $known_hosts
    StrictHostKeyChecking yes
    BatchMode yes
EOF
  chmod 600 ~/.ssh/config
}
