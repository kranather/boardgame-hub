#!/usr/bin/env bats
# cicd/release-notes.sh (F8-16) on a throwaway repository: sections, the
# "Nota:" lines for the users, exclusions, the build line, and the GitHub
# release body built with jq.
# Each @test runs in its own subshell: the exports stay local to it.
# shellcheck disable=SC2030,SC2031

load test_helper

setup() {
  common_setup
  WORK="$BATS_TEST_TMPDIR/work"
  git init -q -b main "$WORK"
  git -C "$WORK" config user.name "Test"
  git -C "$WORK" config user.email "test@example.invalid"
  git -C "$WORK" config commit.gpgsign false
  git -C "$WORK" commit -q --allow-empty -m "chore: start"
  git -C "$WORK" tag v1.0.0
  export RELEASE_DATE=2026-11-29 REPO_URL=https://github.com/owner/repo
}

commit() { # <subject> [body]
  if [ -n "${2:-}" ]; then
    git -C "$WORK" commit -q --allow-empty -m "$1" -m "$2"
  else
    git -C "$WORK" commit -q --allow-empty -m "$1"
  fi
}

notes() { # [args...]: notes from v1.0.0 to HEAD unless other args are given
  if [ "$#" -eq 0 ]; then set -- v1.0.0 HEAD; fi
  run bash -c 'cd "$1" && shift && bash "$0" "$@"' "$CICD_DIR/release-notes.sh" "$WORK" "$@"
}

# the lines of section <title> (up to the next heading)
section() {
  awk -v t="$1" '$0 ~ "^#+ " t "$" { on = 1; next } /^#/ { on = 0 } on && /^- / { print }' <<< "$output"
}

@test "commits grouped by kind, with scope in bold and a link to the commit" {
  commit "feat(groups): invite by link"
  commit "fix: wrong date in the calendar"
  commit "perf(api): faster session list"
  commit "refactor(backend): smaller router"

  notes

  assert_success
  local hash
  hash=$(git -C "$WORK" rev-parse HEAD~3)
  [ "$(section "Novità")" = "- **groups**: invite by link ([${hash:0:7}](https://github.com/owner/repo/commit/${hash}))" ]
  [[ "$(section "Correzioni")" == "- wrong date in the calendar ("* ]]
  [[ "$(section "Prestazioni")" == "- **api**: faster session list ("* ]]
  [[ "$(section "Refactor")" == "- **backend**: smaller router ("* ]]
}

@test "sections come in a fixed order" {
  commit "refactor: r"
  commit "fix: f"
  commit "ci: c"
  commit "feat: n"
  commit "feat!: b"

  notes

  assert_success
  [ "$(grep '^### ' <<< "$output" | tr '\n' '|')" = "### Modifiche incompatibili|### Novità|### Correzioni|### Refactor|### Pipeline e deploy|" ]
}

@test "pipeline and deploy: ci, build, and the scopes cicd, deploy and release whatever the type" {
  commit "ci: new step"
  commit "build(deps): newer node"
  commit "fix(deploy): health check"
  commit "refactor(cicd): shared rules"
  commit "chore(release-tools): not a pipeline scope"

  notes

  assert_success
  [ "$(section "Pipeline e deploy" | wc -l)" -eq 4 ]
  [[ "$(section "Pipeline e deploy")" == *"**deploy**: health check"* ]]
  [[ "$(section "Pipeline e deploy")" == *"**cicd**: shared rules"* ]]
  [ -z "$(section "Correzioni")" ]
  [ -z "$(section "Refactor")" ]
}

@test "docs, test, style, chore, release commits and merges are left out" {
  commit "docs: words"
  commit "test: more"
  commit "style: spaces"
  commit "chore: tidy"
  commit "chore(release): v1.0.1"
  git -C "$WORK" checkout -q -b side
  commit "fix: on a branch"
  git -C "$WORK" checkout -q main
  git -C "$WORK" merge -q --no-ff -m "Merge branch 'side'" side

  notes

  assert_success
  [ "$(grep -c '^- ' <<< "$output")" -eq 1 ]
  [[ "$(section "Correzioni")" == "- on a branch ("* ]]
  if grep -q "Merge branch\|v1.0.1\|words\|tidy" <<< "$output"; then return 1; fi
}

@test "only internal changes: the developer part says so" {
  commit "docs: words"
  commit "test: more"

  notes

  assert_success
  [[ "$output" == *"Solo modifiche interne (documentazione e test)."* ]]
}

@test "breaking: ! in the subject or a footer at the start of a line, with its text" {
  commit "feat(api)!: new contract"
  commit "fix: change" $'Some words.\n\nBREAKING CHANGE: the old field is gone'
  commit "feat: mention" "This is not a BREAKING CHANGE: just a sentence."

  notes

  assert_success
  [ "$(section "Modifiche incompatibili" | wc -l)" -eq 2 ]
  [[ "$(section "Modifiche incompatibili")" == *"**api**: new contract"* ]]
  [[ "$(section "Modifiche incompatibili")" == *"change ("*") — the old field is gone"* ]]
  [[ "$(section "Novità")" == "- mention ("* ]]
}

# --- for the people who use the app (Q14) ------------------------------------------

@test "Nota: lines of the bodies are the part for the users, as written" {
  commit "feat(library): sort by name" $'Sort option.\n\nNota: ora puoi ordinare i giochi per nome'
  commit "fix: invites" $'Nota: gli inviti non spariscono più dopo "segna tutte come lette"\nCo-Authored-By: X <x@example.invalid>'

  notes

  assert_success
  [ "$(section "Per chi usa l'app")" = $'- gli inviti non spariscono più dopo "segna tutte come lette"\n- ora puoi ordinare i giochi per nome' ]
  # the commits are in the developer part too
  [ "$(section "Novità" | wc -l)" -eq 1 ]
}

@test "without any Nota: the users read that only internal things changed" {
  commit "feat: something" "No note for the users."
  commit "fix: x" "Nota senza i due punti non conta"

  notes

  assert_success
  [[ "$output" == *$'## Per chi usa l\'app\n\nMiglioramenti interni.\n'* ]]
}

@test "a Nota: on a docs or chore commit still reaches the users" {
  commit "docs: new guide" "Nota: c'è una guida nuova nella pagina di aiuto"

  notes

  assert_success
  [ "$(section "Per chi usa l'app")" = "- c'è una guida nuova nella pagina di aiuto" ]
}

# --- headings, build line, links --------------------------------------------------------

@test "the build line has the Woodpecker run, the commit and the date" {
  commit "fix: x"
  export CI_PIPELINE_NUMBER=42 CI_PIPELINE_URL=https://ci.example/repos/1/pipeline/42
  export CI_COMMIT_SHA=0123456789abcdef0123456789abcdef01234567

  notes

  assert_success
  grep -qxF "Build: [Woodpecker #42](https://ci.example/repos/1/pipeline/42) · commit [0123456](https://github.com/owner/repo/commit/0123456789abcdef0123456789abcdef01234567) · 2026-11-29" <<< "$output"
}

@test "without CI variables and repository the notes still work" {
  commit "fix: x"
  unset REPO_URL CI_REPO

  notes

  assert_success
  grep -qxF "Build: locale · 2026-11-29" <<< "$output"
  [[ "$(section "Correzioni")" =~ ^-\ x\ \(\`[0-9a-f]{7}\`\)$ ]]
}

@test "--heading-level moves every heading down, for CHANGELOG.md" {
  commit "fix: x"

  notes --heading-level 3 v1.0.0 HEAD

  assert_success
  [ "$(grep '^#' <<< "$output" | tr '\n' '|')" = "### Per chi usa l'app|### Per chi sviluppa|#### Correzioni|" ]
}

@test "first release: an empty <from> means the whole history" {
  commit "feat: first"

  notes "" HEAD

  assert_success
  [[ "$(section "Novità")" == "- first ("* ]]
}

@test "special characters in a subject are printed as they are" {
  # shellcheck disable=SC2016  # literal text on purpose: nothing must expand
  commit 'fix: handle "quotes", `code`, $HOME and a \ backslash'

  notes

  assert_success
  # shellcheck disable=SC2016  # literal text on purpose
  [[ "$(section "Correzioni")" == '- handle "quotes", `code`, $HOME and a \ backslash ('* ]]
}

@test "wrong arguments stop at once" {
  notes v1.0.0
  [ "$status" -eq 2 ]
  notes --heading-level 9 v1.0.0 HEAD
  [ "$status" -eq 2 ]
}

# --- GitHub release: the notes are its body -----------------------------------------------

# fake_github <current full name, or "" for a repository GitHub cannot find>:
# curl answers the GET of the repository (redirects followed) with its
# current name, and the POST of the release with an upload_url. It keeps the
# URL and the JSON of the POST.
fake_github() {
  export FAKE_FULL_NAME=$1
  cat > "$FAKE_BIN/curl" <<'CURL'
#!/usr/bin/env bash
method=GET url="" data=""
while [ "$#" -gt 0 ]; do
  case "$1" in
    -X) method=$2; shift ;;
    -d) data=$2; shift ;;
    https://*) url=$1 ;;
  esac
  shift
done
echo "curl $method $url" >> "$CALLS"
if [ "$method" = POST ]; then
  printf '%s' "$data" > "$BATS_TEST_TMPDIR/payload.json"
  echo '{"upload_url":"https://uploads.example/assets{?name,label}"}'
elif [ -n "$FAKE_FULL_NAME" ]; then
  printf '{"full_name":"%s"}\n' "$FAKE_FULL_NAME"
else
  echo '{"message":"Not Found"}'
fi
CURL
  chmod +x "$FAKE_BIN/curl"
}

# a repository folder with the CI scripts, version 1.2.3 and some notes
release_repo() {
  RREPO="$BATS_TEST_TMPDIR/repo"
  mkdir -p "$RREPO/cicd/ci"
  cp "$CICD_DIR"/ci/*.sh "$RREPO/cicd/ci/"
  echo "1.2.3" > "$RREPO/.release-version"
  echo "## Per chi usa l'app" > "$RREPO/.release-notes.md"
}

@test "github-release.sh: a repository renamed on GitHub gets its release under the new name" {
  command -v jq > /dev/null || skip "jq not installed"
  release_repo
  fake_github owner/new-name
  export GITHUB_TOKEN=t CI_REPO=owner/old-name

  run bash "$RREPO/cicd/ci/github-release.sh"

  assert_success
  called "curl GET https://api.github.com/repos/owner/old-name"
  called "curl POST https://api.github.com/repos/owner/new-name/releases"
  [[ "$output" == *"ora si chiama owner/new-name"* ]]
}

@test "github-release.sh: a repository GitHub cannot find stops before any POST" {
  command -v jq > /dev/null || skip "jq not installed"
  release_repo
  fake_github ""
  export GITHUB_TOKEN=t CI_REPO=owner/gone

  run bash "$RREPO/cicd/ci/github-release.sh"

  [ "$status" -ne 0 ]
  [[ "$output" == *"GitHub non trova il repository owner/gone"* ]]
  if calls_log | grep -q "^curl POST"; then echo "a release was attempted"; return 1; fi
}


@test "github-release.sh sends the notes as body, as valid JSON whatever they contain" {
  command -v jq > /dev/null || skip "jq not installed"
  local repo="$BATS_TEST_TMPDIR/repo"
  mkdir -p "$repo/cicd/ci"
  cp "$CICD_DIR"/ci/*.sh "$repo/cicd/ci/"
  echo "1.2.3" > "$repo/.release-version"
  # shellcheck disable=SC2016  # literal Markdown with backticks
  printf '%s\n' '## Per chi usa l'"'"'app' '' '- "virgolette", \ e `codice`' > "$repo/.release-notes.md"
  fake_github owner/repo
  export GITHUB_TOKEN=t CI_REPO=owner/repo

  run bash "$repo/cicd/ci/github-release.sh"

  assert_success
  [ "$(jq -r .tag_name "$BATS_TEST_TMPDIR/payload.json")" = "v1.2.3" ]
  [ "$(jq -r .body "$BATS_TEST_TMPDIR/payload.json" | tr -d '\r')" = "$(cat "$repo/.release-notes.md")" ]  # tr: jq on Windows ends lines with CRLF
}

@test "github-release.sh refuses to create a release without notes" {
  local repo="$BATS_TEST_TMPDIR/repo"
  mkdir -p "$repo/cicd/ci"
  cp "$CICD_DIR"/ci/*.sh "$repo/cicd/ci/"
  echo "1.2.3" > "$repo/.release-version"
  export GITHUB_TOKEN=t CI_REPO=owner/repo

  run bash "$repo/cicd/ci/github-release.sh"

  [ "$status" -ne 0 ]
  [[ "$output" == *".release-notes.md manca o è vuoto"* ]]
  [ ! -s "$CALLS" ]
}
