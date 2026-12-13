#!/usr/bin/env bash
# Telegram message when a deploy pipeline starts and when it ends (GH-25),
# from .woodpecker/testing.yaml and production.yaml:
#   bash cicd/ci/notify-telegram.sh start|end
# Best effort: it always exits 0, a message that cannot be sent is only
# reported in the log, with the reason Telegram gives. The token stays out of
# the log and of the process list: curl reads the URL from its standard input,
# and its messages are dropped.
#
# In: TELEGRAM_BOT_TOKEN TELEGRAM_CHAT_ID (secrets), ENV_LABEL, CI_COMMIT_BRANCH,
#     CI_COMMIT_SHA, CI_COMMIT_MESSAGE, CI_PIPELINE_URL; CI_PIPELINE_STATUS (end)
set -uo pipefail

REPO_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)

warn() {
  echo "ATTENZIONE: notifica Telegram non inviata: $1" >&2
  exit 0
}

case "${1:-}" in
  start) result="🚀 started" ;;
  end)
    case "${CI_PIPELINE_STATUS:-}" in
      success) result="✅ success" ;;
      failure) result="❌ failure" ;;
      *) result="finished" ;;
    esac
    ;;
  *) warn "uso: $(basename "$0") start|end" ;;
esac

token=${TELEGRAM_BOT_TOKEN:-}
chat=${TELEGRAM_CHAT_ID:-}
# a newline pasted with a secret would break the request
token=${token//[[:space:]]/}
chat=${chat//[[:space:]]/}
if [ -z "$token" ] || [ -z "$chat" ]; then warn "TELEGRAM_BOT_TOKEN o TELEGRAM_CHAT_ID vuoti"; fi

sha=${CI_COMMIT_SHA:-}
# The title comes from git: for a manual run CI_COMMIT_MESSAGE need not be the
# title of the commit. It is the fallback.
title=$(git -c safe.directory="$REPO_DIR" -C "$REPO_DIR" log -1 --format=%s "${sha:-HEAD}" 2>/dev/null) ||
  title=${CI_COMMIT_MESSAGE%%$'\n'*}

text="BoardGame Hub · ${ENV_LABEL:-pipeline}: $result
${CI_COMMIT_BRANCH:-?} @ ${sha:0:8}
$title
${CI_PIPELINE_URL:-}"

# the body of the answer, then the HTTP code on a line of its own
response=$(printf 'url = "https://api.telegram.org/bot%s/sendMessage"\n' "$token" |
  curl --config - --silent --max-time 10 --write-out '\n%{http_code}' \
    --data-urlencode "chat_id=$chat" --data-urlencode "text=$text" 2>/dev/null)
status=$?

[ "$status" -eq 0 ] || warn "curl è uscito con $status"
code=${response##*$'\n'}
# "description" says what is wrong, e.g. "Bad Request: chat not found"
reason=$(sed -n 's/.*"description":"\([^"]*\)".*/\1/p' <<< "$response")
[ "$code" = 200 ] || warn "Telegram ha risposto $code${reason:+: ${reason//"$token"/***}}"
echo "Notifica Telegram inviata ($result)"
