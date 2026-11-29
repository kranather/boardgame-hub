#!/usr/bin/env bash
# Second half of the backup (F8-07), step db-backup-store: the dump made by
# db-backup.sh goes to the deploy server, in $DEPLOY_ROOT/backups/ (folder
# 700, file 600, owner = deploy user), through the deploy SSH key and with
# host key checking. The copy is checked with sha256, and only then the dumps
# beyond the last BACKUP_KEEP (5) are deleted. Any failure stops the pipeline
# before "migrate". The local copy is deleted at the end.
#
# In: DEPLOY_HOST DEPLOY_USER SSH_KEY DEPLOY_ROOT, optional BACKUP_KEEP
# shellcheck disable=SC2029  # the remote commands are built here, on purpose
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
REPO_DIR=$(cd "$SCRIPT_DIR/../.." && pwd)
# shellcheck source=cicd/ci/db-urls.sh
source "$SCRIPT_DIR/db-urls.sh"  # for require
# shellcheck source=cicd/ci/ssh-setup.sh
source "$SCRIPT_DIR/ssh-setup.sh"

require DEPLOY_ROOT
keep=${BACKUP_KEEP:-5}
if ! [[ "$keep" =~ ^[1-9][0-9]*$ ]]; then
  echo "ERRORE: BACKUP_KEEP deve essere un numero maggiore di zero, non '$keep'" >&2
  exit 2
fi

shopt -s nullglob
dumps=("$REPO_DIR"/db-backup/*.dump)
if [ "${#dumps[@]}" -ne 1 ]; then
  echo "ERRORE: serve un solo dump in db-backup/, ce ne sono ${#dumps[@]}: lo step db-backup non è andato" >&2
  exit 1
fi
dump=${dumps[0]}
name=$(basename "$dump")
trap 'rm -rf "$REPO_DIR/db-backup"' EXIT

ssh_setup "$REPO_DIR"
dir="$DEPLOY_ROOT/backups"

ssh "$DEPLOY_HOST" "mkdir -p $dir && chmod 700 $dir"
rsync -tz --chmod=F600 "$dump" "$DEPLOY_HOST:$dir/$name"

local_sum=$(sha256sum "$dump" | cut -d' ' -f1)
remote_sum=$(ssh "$DEPLOY_HOST" "sha256sum $dir/$name" | cut -d' ' -f1)
if [ -z "$local_sum" ] || [ "$local_sum" != "$remote_sum" ]; then
  echo "ERRORE: il dump copiato su $DEPLOY_HOST non coincide con quello originale: le migrazioni non partono" >&2
  exit 1
fi
echo "OK: $dir/$name (sha256 $local_sum)"

# Old dumps: names sort by date; only files that look like ours are touched
ssh "$DEPLOY_HOST" "cd $dir && ls -1 | grep -E '^[a-z0-9_]+-[0-9]{8}T[0-9]{6}Z-.*\.dump\$' | sort -r | tail -n +$((keep + 1)) | xargs -r rm -f --"
echo "Ultimi $keep dump conservati in $dir"
