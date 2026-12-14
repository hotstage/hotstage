#!/usr/bin/env bash
# Tests for the corpus checks: the entry schema and scripts/check-corpus.sh.
# Each case builds a small corpus in a temporary git repository, from the
# real schemas, feature vocabulary and script, and checks whether the
# checks accept or reject it.
#
# Usage: scripts/test-check-corpus.sh
#
# Needs check-jsonschema and mikefarah's yq, version 4, as for
# scripts/check-corpus.sh (see corpus/README.md). Set CHECK_JSONSCHEMA and
# YQ to their paths if they aren't on PATH under those names.
#
# Prints one line per case and exits 1 if any case fails.

set -euo pipefail

repo_root=$(git rev-parse --show-toplevel)
check_jsonschema=${CHECK_JSONSCHEMA:-check-jsonschema}
export YQ=${YQ:-yq}

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

failures=0
cases=0

# A valid entry in format 1.1, without a variant. Tests change it with yq.
base_entry() {
  cat <<'EOF'
schema-version: "1.1"
id: example--repo--ci
source:
  owner: example
  repo: repo
  commit: 0123456789abcdef0123456789abcdef01234567
workflow: .github/workflows/ci.yml
jobs: all
trigger:
  event: push
  ref: refs/heads/main
platforms:
  - labels: [ubuntu-latest]
    os: linux
    arch: x64
    runner-type: standard
features: [matrix]
requirements:
  secrets: []
  variables: []
  network: internet
licence:
  spdx: MIT
  file: LICENSE
  method: github-api
  checked: 2026-12-13
status:
  state: active
provenance:
  added: 2026-12-13
  selection: Test entry for scripts/test-check-corpus.sh.
EOF
}

# new_corpus: start an empty corpus in a fresh repository.
new_corpus() {
  rm -rf "$work/repo"
  mkdir -p "$work/repo/corpus/entries" "$work/repo/scripts" \
    "$work/repo/tools/census"
  cp -r "$repo_root/corpus/schema" "$repo_root/corpus/features.yaml" \
    "$work/repo/corpus/"
  cp "$repo_root/tools/census/taxonomy.csv" "$work/repo/tools/census/"
  cp "$repo_root/scripts/check-corpus.sh" "$work/repo/scripts/"
  git -C "$work/repo" init --quiet
}

# add_entry FILE YQ-EXPRESSION: write the base entry, changed by the
# expression, to corpus/entries/FILE.
add_entry() {
  base_entry | "$YQ" "$2" - >"$work/repo/corpus/entries/$1"
}

# run_checks: run the schema and the script over the corpus, as CI does.
run_checks() {
  (
    cd "$work/repo"
    "$check_jsonschema" --schemafile corpus/schema/entry.schema.json \
      corpus/entries/*.yaml && scripts/check-corpus.sh
  ) >"$work/out" 2>&1
}

# expect pass|fail NAME [TEXT]: run the checks and compare the outcome. For
# a failure, TEXT must appear in the output, so that the case fails for the
# reason it tests.
expect() {
  local want=$1 name=$2 text=${3:-} got=pass
  cases=$((cases + 1))
  run_checks || got=fail
  if [[ $got == "$want" && ( -z $text || $(<"$work/out") == *"$text"* ) ]]
  then
    printf 'ok      %s\n' "$name"
  else
    printf 'FAILED  %s (expected %s%s, got %s)\n' "$name" "$want" \
      "${text:+ with \"$text\"}" "$got"
    sed 's/^/        /' "$work/out"
    failures=$((failures + 1))
  fi
}

new_corpus
add_entry example--repo--ci.yaml '.'
expect pass "an entry without a variant"

new_corpus
add_entry example--repo--ci.yaml '.schema-version = "1.0"'
expect pass "a format 1.0 entry stays valid"

new_corpus
add_entry example--repo--ci--dispatch.yaml \
  '.variant = "dispatch" | .id = "example--repo--ci--dispatch"'
expect pass "an entry with a variant, and the variant in its id"

new_corpus
add_entry example--repo--ci.yaml '.'
add_entry example--repo--ci--windows.yaml \
  '.variant = "windows" | .id = "example--repo--ci--windows"'
add_entry example--repo--ci--pull-request.yaml \
  '.variant = "pull-request" | .id = "example--repo--ci--pull-request"'
expect pass "several entries for one workflow, told apart by variant"

new_corpus
add_entry example--repo--ci.yaml '.variant = "dispatch"'
expect fail "a variant that is missing from the id" \
  'should be "example--repo--ci--dispatch"'

new_corpus
add_entry example--repo--ci--dispatch.yaml '.id = "example--repo--ci--dispatch"'
expect fail "an id with a variant part but no variant field" \
  'should be "example--repo--ci"'

new_corpus
add_entry example--repo--ci--push.yaml \
  '.variant = "dispatch" | .id = "example--repo--ci--push"'
expect fail "an id whose variant part differs from the variant" \
  'should be "example--repo--ci--dispatch"'

new_corpus
add_entry example--repo--ci--dispatch.yaml \
  '.schema-version = "1.0" | .variant = "dispatch" | .id = "example--repo--ci--dispatch"'
expect fail "a variant in an entry that states format 1.0" "schema-version"

new_corpus
add_entry example--repo--ci--windows-x64.yaml \
  '.variant = "Windows_x64" | .id = "example--repo--ci--windows-x64"'
expect fail "a variant with characters an id part can't have" "variant"

new_corpus
add_entry example--repo--ci--a--b.yaml \
  '.variant = "a--b" | .id = "example--repo--ci--a--b"'
expect fail "a variant with a double hyphen" "variant"

new_corpus
add_entry example--repo--ci--dispatch.yaml \
  '.variant = "dispatch" | .id = "example--repo--ci--dispatch"'
add_entry example--repo--ci--dispatch-copy.yaml \
  '.variant = "dispatch" | .id = "example--repo--ci--dispatch"'
expect fail "two entries with the same workflow and variant" "is also used by"

new_corpus
add_entry example--repo--ci.yaml '.schema-version = "1.2"'
expect pass "a format 1.2 entry without determinism"

new_corpus
add_entry example--repo--ci.yaml \
  '.schema-version = "1.2" | .determinism = ["time-dependent", "external-content", "moving-refs"]'
expect pass "a format 1.2 entry with every determinism class"

new_corpus
add_entry example--repo--ci.yaml '.determinism = ["moving-refs"]'
expect fail "determinism in an entry that states format 1.1" "schema-version"

new_corpus
add_entry example--repo--ci.yaml \
  '.schema-version = "1.0" | .determinism = ["moving-refs"]'
expect fail "determinism in an entry that states format 1.0" "schema-version"

new_corpus
add_entry example--repo--ci.yaml \
  '.schema-version = "1.2" | .determinism = ["date-dependent"]'
expect fail "a determinism class that doesn't exist" "determinism"

new_corpus
add_entry example--repo--ci.yaml \
  '.schema-version = "1.2" | .determinism = ["moving-refs", "moving-refs"]'
expect fail "a determinism class listed twice" "determinism"

new_corpus
add_entry example--repo--ci.yaml '.schema-version = "1.2" | .determinism = []'
expect fail "an empty determinism list" "determinism"

new_corpus
add_entry example--repo--ci.yaml \
  '.schema-version = "1.2" | .determinism = "moving-refs"'
expect fail "determinism as a string, not a list" "determinism"

printf '\n%d of %d cases passed.\n' "$((cases - failures))" "$cases"
((failures == 0))
