#!/usr/bin/env bats
# cicd/bump-version.sh on a throwaway repository with a local "origin"
# (F8-09): which commits make which jump, the check that HEAD is the last
# commit of the branch, and the atomic push of commit and tag.
# Each @test runs in its own subshell: the exports stay local to it.
# shellcheck disable=SC2030,SC2031

load test_helper

# $WORK: clone on main, $ORIGIN: its bare origin. package.json at 1.2.3, tag v1.2.3.
setup() {
  common_setup
  ORIGIN="$BATS_TEST_TMPDIR/origin.git"
  WORK="$BATS_TEST_TMPDIR/work"
  git init -q --bare -b main "$ORIGIN"
  git init -q -b main "$WORK"
  mkdir -p "$WORK/frontend" "$WORK/cicd"
  printf '{\n  "name": "frontend",\n  "version": "1.2.3",\n  "private": true\n}\n' > "$WORK/frontend/package.json"
  cp "$CICD_DIR/bump-version.sh" "$CICD_DIR/commit-rules.sh" "$CICD_DIR/release-notes.sh" "$WORK/cicd/"
  git -C "$WORK" config user.name "Test"
  git -C "$WORK" config user.email "test@example.invalid"
  git -C "$WORK" config commit.gpgsign false
  git -C "$WORK" remote add origin "$ORIGIN"
  git -C "$WORK" add -A
  git -C "$WORK" commit -q -m "chore: start"
  git -C "$WORK" tag v1.2.3
  git -C "$WORK" push -q origin main v1.2.3
  export CI_COMMIT_BRANCH=main
}

# commit <subject> [body]: an empty commit, pushed to origin
commit() {
  if [ -n "${2:-}" ]; then
    git -C "$WORK" commit -q --allow-empty -m "$1" -m "$2"
  else
    git -C "$WORK" commit -q --allow-empty -m "$1"
  fi
  git -C "$WORK" push -q origin main
}

bump() { # <mode>
  run bash -c 'cd "$1" && bash cicd/bump-version.sh "$2"' _ "$WORK" "$1"
}

new_version() { cat "$WORK/.release-version"; }

# `assert_success` and friends: test_helper.bash

@test "a feat is a minor jump" {
  commit "feat(groups): something new"
  bump prepare
  assert_success
  [ "$(new_version)" = "1.3.0" ]
}

@test "a fix, a perf and a refactor are a patch jump" {
  commit "refactor: tidy"
  bump prepare
  assert_success
  [ "$(new_version)" = "1.2.4" ]
}

@test "only docs, tests and chores are a patch jump too" {
  commit "docs: words"
  commit "test: more"
  bump prepare
  assert_success
  [ "$(new_version)" = "1.2.4" ]
}

@test "the highest jump wins" {
  commit "fix: a"
  commit "feat: b"
  commit "fix: c"
  bump prepare
  assert_success
  [ "$(new_version)" = "1.3.0" ]
}

@test "a ! in the subject is a major jump" {
  commit "feat(api)!: new contract"
  bump prepare
  assert_success
  [ "$(new_version)" = "2.0.0" ]
}

@test "BREAKING CHANGE: at the start of a body line is a major jump" {
  commit "fix: change" $'Some words.\n\nBREAKING CHANGE: the old field is gone'
  bump prepare
  assert_success
  [ "$(new_version)" = "2.0.0" ]
}

@test "BREAKING-CHANGE: is a major jump too" {
  commit "fix: change" $'BREAKING-CHANGE: the old field is gone'
  bump prepare
  assert_success
  [ "$(new_version)" = "2.0.0" ]
}

@test "the words BREAKING CHANGE inside a sentence are not a major jump" {
  commit "feat: something" "This is not a BREAKING CHANGE, just a mention."
  bump prepare
  assert_success
  [ "$(new_version)" = "1.3.0" ]
}

@test "a line of the body that looks like a feat is not a feat" {
  commit "docs: words" $'feat: only text in the body'
  bump prepare
  assert_success
  [ "$(new_version)" = "1.2.4" ]
}

@test "commits before the last tag do not count" {
  git -C "$WORK" commit -q --allow-empty -m "feat!: old and already released"
  git -C "$WORK" tag v2.0.0
  git -C "$WORK" push -q origin main v2.0.0
  sed -i 's/"1.2.3"/"2.0.0"/' "$WORK/frontend/package.json"
  git -C "$WORK" commit -q -am "chore(release): v2.0.0"
  git -C "$WORK" push -q origin main
  commit "fix: after"
  bump prepare
  assert_success
  [ "$(new_version)" = "2.0.1" ]
}

@test "prepare changes only the version line, and makes no commit" {
  commit "feat: x"
  local before
  before=$(git -C "$WORK" rev-parse HEAD)
  bump prepare
  assert_success
  [ "$(git -C "$WORK" rev-parse HEAD)" = "$before" ]
  diff <(printf '{\n  "name": "frontend",\n  "version": "1.3.0",\n  "private": true\n}\n') "$WORK/frontend/package.json"
}

@test "an invalid mode stops at once" {
  bump unknown
  [ "$status" -eq 2 ]
}

# --- HEAD must be the last commit of the branch ---------------------------------

@test "prepare stops when the branch moved after the run started" {
  commit "feat: x"
  # someone else pushes a commit that this run does not have
  git clone -q "$ORIGIN" "$BATS_TEST_TMPDIR/other"
  git -C "$BATS_TEST_TMPDIR/other" -c user.name=T -c user.email=t@example.invalid \
    -c commit.gpgsign=false commit -q --allow-empty -m "fix: newer"
  git -C "$BATS_TEST_TMPDIR/other" push -q origin main

  bump prepare

  [ "$status" -ne 0 ]
  [[ "$output" == *"non è l'ultimo commit di origin/main"* ]]
  [ ! -e "$WORK/.release-version" ]
  grep -q '"1.2.3"' "$WORK/frontend/package.json"
}

# --- publish: commit and tag in one atomic push ------------------------------------

@test "publish puts the release commit and its tag on origin" {
  commit "feat: x"
  bump prepare
  assert_success
  bump publish
  assert_success

  [ "$(git -C "$ORIGIN" log -1 --format=%s main)" = "chore(release): v1.3.0" ]
  [ "$(git -C "$ORIGIN" rev-parse "v1.3.0^{commit}")" = "$(git -C "$ORIGIN" rev-parse main)" ]
}

@test "publish refused by origin leaves neither the commit nor the tag there" {
  commit "feat: x"
  bump prepare
  assert_success
  # the branch moves after the version was calculated: the push is not a fast-forward
  git clone -q "$ORIGIN" "$BATS_TEST_TMPDIR/other"
  git -C "$BATS_TEST_TMPDIR/other" -c user.name=T -c user.email=t@example.invalid \
    -c commit.gpgsign=false commit -q --allow-empty -m "fix: newer"
  git -C "$BATS_TEST_TMPDIR/other" push -q origin main
  local origin_head
  origin_head=$(git -C "$ORIGIN" rev-parse main)

  bump publish

  [ "$status" -ne 0 ]
  [ "$(git -C "$ORIGIN" rev-parse main)" = "$origin_head" ]
  [ -z "$(git -C "$ORIGIN" tag --list v1.3.0)" ]
}

@test "publish with a tag already on origin leaves no release commit there either" {
  commit "feat: x"
  bump prepare
  assert_success
  # the tag of the new version was created by someone else in the meantime
  git clone -q "$ORIGIN" "$BATS_TEST_TMPDIR/other"
  git -C "$BATS_TEST_TMPDIR/other" tag v1.3.0
  git -C "$BATS_TEST_TMPDIR/other" push -q origin v1.3.0
  local origin_head
  origin_head=$(git -C "$ORIGIN" rev-parse main)

  bump publish

  [ "$status" -ne 0 ]
  [ "$(git -C "$ORIGIN" rev-parse main)" = "$origin_head" ]
}

# --- release notes and CHANGELOG.md (F8-16) ------------------------------------------

@test "prepare writes the release notes of the same commits" {
  commit "feat: x" "Nota: una cosa nuova"
  export RELEASE_DATE=2026-11-29
  bump prepare
  assert_success
  grep -qx "## Per chi usa l'app" "$WORK/.release-notes.md"
  grep -qx -- "- una cosa nuova" "$WORK/.release-notes.md"
  grep -q -- "^- x (" "$WORK/.release-notes.md"
}

@test "prepare starts CHANGELOG.md, then adds each version at the top" {
  export RELEASE_DATE=2026-11-29
  commit "feat: first"
  bump prepare
  assert_success
  [ "$(head -n 1 "$WORK/CHANGELOG.md")" = "# Changelog" ]
  grep -qx "## v1.3.0 — 2026-11-29" "$WORK/CHANGELOG.md"
  grep -qx "### Per chi sviluppa" "$WORK/CHANGELOG.md"
  grep -qx "#### Novità" "$WORK/CHANGELOG.md"
  bump publish
  assert_success

  commit "fix: second"
  bump prepare
  assert_success
  [ "$(grep '^## v' "$WORK/CHANGELOG.md" | tr '\n' '|')" = "## v1.3.1 — 2026-11-29|## v1.3.0 — 2026-11-29|" ]
  # the newer section has only the newer commit
  [ "$(awk '/^## v1.3.1/ { on = 1; next } /^## v/ { on = 0 } on && /^- /' "$WORK/CHANGELOG.md" | wc -l)" -eq 1 ]
  [ "$(head -n 1 "$WORK/CHANGELOG.md")" = "# Changelog" ]
}

@test "publish commits CHANGELOG.md with the version" {
  commit "feat: x"
  bump prepare
  assert_success
  bump publish
  assert_success
  [ "$(git -C "$ORIGIN" show --name-only --format= main | sort | tr '\n' ' ')" = "CHANGELOG.md frontend/package.json " ]
}
