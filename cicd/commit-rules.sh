# shellcheck shell=bash
# Conventional Commits rules shared by bump-version.sh (how big the version
# jump is) and release-notes.sh (which section a commit goes to), so the two
# can never disagree (F8-16). Extended regular expressions, for grep -E and
# [[ =~ ]].

# shellcheck disable=SC2034  # used by the scripts that source this file

# optional scope, lower case: feat(api):
SCOPE_RE='(\([a-z0-9._/-]+\))?'

# major: "!" before the colon in the subject, or a footer at the start of a
# line of the body (the words in the middle of a sentence do not count)
BREAKING_SUBJECT_RE="^[a-z]+${SCOPE_RE}!:"
BREAKING_FOOTER_RE='^BREAKING[ -]CHANGE: '

# minor and patch: subjects only
MINOR_RE="^feat${SCOPE_RE}:"
PATCH_RE="^(fix|perf|refactor)${SCOPE_RE}:"

# a subject in the Conventional Commits form: type, scope, "!", description
SUBJECT_RE="^([a-z]+)(\(([a-z0-9._/-]+)\))?(!)?: (.*)$"

# release notes: every commit with one of these scopes is "pipeline and
# deploy", whatever its type (fix(deploy):, refactor(cicd):)
PIPELINE_SCOPE_RE='^(cicd|deploy|release)$'

# release notes: a line of the body for the people who use the app, in
# Italian (decision Q14): "Nota: ora puoi ..."
USER_NOTE_RE='^Nota: '

# commits made by the release itself: never in the notes
RELEASE_COMMIT_RE='^chore\(release\): '
