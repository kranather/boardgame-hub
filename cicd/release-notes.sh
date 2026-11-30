#!/usr/bin/env bash
# Release notes in Markdown from the commits between two git references
# (F8-16, docs/RELEASE.md). Two parts (decision Q14):
#   - for the people who use the app: the "Nota: ..." lines of the commit
#     bodies, in Italian, as written;
#   - for the developers: one line per commit, grouped by kind, with the
#     build that produced the version.
#
#   release-notes.sh [--heading-level N] <from> <to>
#     <from>  last tag (v1.4.0), or "" for the whole history (first release)
#     <to>    usually HEAD
#     --heading-level N  level of the two main headings (default 2: release
#                        on GitHub; 3 inside CHANGELOG.md)
#
# Optional: REPO_URL (or CI_REPO = owner/name) for the links to the commits;
# CI_PIPELINE_NUMBER, CI_PIPELINE_URL, CI_COMMIT_SHA for the build line;
# RELEASE_DATE (default: today, UTC).
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=cicd/commit-rules.sh
source "$SCRIPT_DIR/commit-rules.sh"

level=2
if [ "${1:-}" = --heading-level ]; then
  level=${2:-}
  shift 2 || true
fi
if ! [[ "$level" =~ ^[1-5]$ ]] || [ "$#" -ne 2 ]; then
  echo "uso: $(basename "$0") [--heading-level 1-5] <da> <a>" >&2
  exit 2
fi
from=$1
to=$2

h1=$(printf '%*s' "$level" '' | tr ' ' '#')
h2="${h1}#"

repo_url=${REPO_URL:-}
if [ -z "$repo_url" ] && [ -n "${CI_REPO:-}" ]; then
  repo_url="https://github.com/${CI_REPO}"
fi

if [ -n "$from" ]; then
  range="${from}..${to}"
else
  range=$to
fi

# one entry per section, in the order they are printed
sections=(breaking feat fix perf refactor pipeline)
declare -A title=(
  [breaking]="Modifiche incompatibili"
  [feat]="Novità"
  [fix]="Correzioni"
  [perf]="Prestazioni"
  [refactor]="Refactor"
  [pipeline]="Pipeline e deploy"
)
declare -A lines=()
user_notes=()

commit_ref() { # <hash>
  local short=${1:0:7}
  if [ -n "$repo_url" ]; then
    printf '[%s](%s/commit/%s)' "$short" "$repo_url" "$1"
  else
    # shellcheck disable=SC2016  # the backticks are Markdown, not a command
    printf '`%s`' "$short"
  fi
}

# %x1f between fields, %x1e after each commit: bodies can hold anything else
while IFS=$'\x1f' read -r -d $'\x1e' hash subject body; do
  hash=${hash#$'\n'}
  [ -n "$hash" ] || continue
  [[ "$subject" =~ $RELEASE_COMMIT_RE ]] && continue

  # lines for the users, from any kind of commit
  while IFS= read -r note_line; do
    [[ "$note_line" =~ $USER_NOTE_RE ]] && user_notes+=("${note_line#Nota: }")
  done <<< "$body"

  [[ "$subject" =~ $SUBJECT_RE ]] || continue
  type=${BASH_REMATCH[1]}
  scope=${BASH_REMATCH[3]}
  bang=${BASH_REMATCH[4]}
  description=${BASH_REMATCH[5]}

  footer=""
  while IFS= read -r body_line; do
    if [[ "$body_line" =~ $BREAKING_FOOTER_RE ]]; then
      footer=${body_line#BREAKING[ -]CHANGE: }
      break
    fi
  done <<< "$body"

  if [ -n "$bang" ] || [ -n "$footer" ]; then
    section=breaking
  elif [ "$type" = ci ] || [ "$type" = build ] || [[ "$scope" =~ $PIPELINE_SCOPE_RE ]]; then
    section=pipeline
  else
    case "$type" in
      feat|fix|perf|refactor) section=$type ;;
      *) continue ;;  # docs, test, style, chore, revert...: internal
    esac
  fi

  entry="- "
  [ -n "$scope" ] && entry+="**${scope}**: "
  entry+="${description} ($(commit_ref "$hash"))"
  [ -n "$footer" ] && entry+=" — ${footer}"
  lines[$section]+="${entry}"$'\n'
done < <(git log --no-merges --format='%H%x1f%s%x1f%b%x1e' "$range")

# --- output ---------------------------------------------------------------------------

printf '%s Per chi usa l'"'"'app\n\n' "$h1"
if [ "${#user_notes[@]}" -eq 0 ]; then
  printf 'Miglioramenti interni.\n'
else
  printf -- '- %s\n' "${user_notes[@]}"
fi

printf '\n%s Per chi sviluppa\n\n' "$h1"
build="Build: "
if [ -n "${CI_PIPELINE_NUMBER:-}" ] && [ -n "${CI_PIPELINE_URL:-}" ]; then
  build+="[Woodpecker #${CI_PIPELINE_NUMBER}](${CI_PIPELINE_URL})"
elif [ -n "${CI_PIPELINE_NUMBER:-}" ]; then
  build+="Woodpecker #${CI_PIPELINE_NUMBER}"
else
  build+="locale"
fi
if [ -n "${CI_COMMIT_SHA:-}" ]; then
  build+=" · commit $(commit_ref "$CI_COMMIT_SHA")"
fi
build+=" · ${RELEASE_DATE:-$(date -u +%F)}"
printf '%s\n' "$build"

printed=0
for section in "${sections[@]}"; do
  [ -n "${lines[$section]:-}" ] || continue
  printf '\n%s %s\n\n%s' "$h2" "${title[$section]}" "${lines[$section]}"
  printed=1
done
if [ "$printed" -eq 0 ]; then
  printf '\nSolo modifiche interne (documentazione e test).\n'
fi
