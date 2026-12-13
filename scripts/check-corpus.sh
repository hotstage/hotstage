#!/usr/bin/env bash
# Check what the JSON Schemas in corpus/schema/ can't: rules that span
# files. See corpus/README.md.
#
# Usage: scripts/check-corpus.sh
#
# Needs mikefarah's yq, version 4 (https://github.com/mikefarah/yq), on PATH
# or named by the YQ environment variable. Run check-jsonschema first (see
# corpus/README.md): this script assumes each file already matches its
# schema, and checks that:
#
#   - feature ids in corpus/features.yaml are unique;
#   - every census value in corpus/features.yaml is a category in
#     tools/census/taxonomy.csv;
#   - every file in corpus/entries/ is named <id>.yaml, from its own id;
#   - every id is the one derived from its source, workflow and variant;
#   - entry ids are unique;
#   - every feature an entry lists is in corpus/features.yaml; and
#   - every payload fixture an entry names exists.
#
# Prints each problem as "file: message" and exits 1 if there are any.

set -euo pipefail

# Byte-wise character classes, so that [^a-z0-9] means ASCII only.
export LC_ALL=C

repo_root=$(git rev-parse --show-toplevel)
cd "$repo_root"

readonly features_file=corpus/features.yaml
readonly taxonomy_file=tools/census/taxonomy.csv
readonly entries_dir=corpus/entries
yq=${YQ:-yq}

yq_version=$("$yq" --version 2>/dev/null || true)
if [[ $yq_version != *mikefarah/yq*' v4.'* ]]; then
  printf "error: %s isn't mikefarah's yq version 4; see corpus/README.md\n" \
    "$yq" >&2
  exit 2
fi

problems=0
problem() {
  printf '%s: %s\n' "$1" "$2"
  problems=$((problems + 1))
}

# Lowercase, replace each run of characters other than a-z and 0-9 with
# one hyphen, and trim hyphens from both ends.
normalise() {
  local s=${1,,}
  s=${s//[^a-z0-9]/-}
  while [[ $s == *--* ]]; do s=${s//--/-}; done
  s=${s#-}
  s=${s%-}
  printf '%s' "$s"
}

# Census categories: rows of kind "category" in the taxonomy. The first two
# columns never contain commas or quotes.
declare -A categories=()
while IFS=, read -r kind code _; do
  if [[ $kind == category ]]; then categories[$code]=1; fi
done <"$taxonomy_file"

# Features: one line per feature, "id<TAB>census categories".
declare -A features=()
while IFS=$'\t' read -r id census; do
  if [[ -n ${features[$id]:-} ]]; then
    problem "$features_file" "feature \"$id\" is defined more than once"
  fi
  features[$id]=1
  for code in $census; do
    if [[ -z ${categories[$code]:-} ]]; then
      problem "$features_file" \
        "feature \"$id\": census category \"$code\" isn't in $taxonomy_file"
    fi
  done
done < <("$yq" -r '.features[] | [.id, (.census | join(" "))] | @tsv' \
  "$features_file")

# Entries: every file in the folder must be an entry.
shopt -s nullglob
entry_files=()
for path in "$entries_dir"/* "$entries_dir"/.[!.]*; do
  if [[ $path == *.yaml && -f $path ]]; then
    entry_files+=("$path")
  else
    problem "$path" "not an entry: entries are files named <id>.yaml"
  fi
done

declare -A seen_ids=()
if ((${#entry_files[@]} > 0)); then
  # One yq process reads every entry: one line per file. Tabs are
  # whitespace to read, so empty fields would merge: yq writes "-" instead.
  while IFS=$'\t' read -r path id owner repo workflow variant payload \
    entry_features; do
    name=${path##*/}
    if [[ $name != "$id.yaml" ]]; then
      problem "$path" "file name doesn't match id \"$id\"; name it $id.yaml"
    fi

    stem=${workflow##*/}
    stem=${stem%.yaml}
    stem=${stem%.yml}
    expected="$(normalise "$owner")--$(normalise "$repo")--$(normalise "$stem")"
    # From format 1.1, an optional variant tells apart several entries for
    # one workflow. The schema keeps it to the characters an id part allows.
    if [[ $variant != - ]]; then expected+="--$variant"; fi
    if [[ $id != "$expected" ]]; then
      problem "$path" "id \"$id\" should be \"$expected\", from its source, workflow and variant"
    fi

    if [[ -n ${seen_ids[$id]:-} ]]; then
      problem "$path" "id \"$id\" is also used by ${seen_ids[$id]}"
    else
      seen_ids[$id]=$path
    fi

    if [[ $payload == - ]]; then payload=; fi
    if [[ $entry_features == - ]]; then entry_features=; fi
    for feature in $entry_features; do
      if [[ -z ${features[$feature]:-} ]]; then
        problem "$path" "feature \"$feature\" isn't in $features_file"
      fi
    done

    if [[ -n $payload && ! -f corpus/$payload ]]; then
      problem "$path" "payload fixture corpus/$payload doesn't exist"
    fi
  done < <("$yq" -r '[filename, .id, .source.owner, .source.repo, .workflow,
      (.variant // "-"), (.trigger.payload // "-"),
      ((.features // []) | join(" ") | sub("^$"; "-"))] | @tsv' \
    "${entry_files[@]}")
fi

if ((problems > 0)); then
  printf '\n%d problem(s) found. See corpus/README.md.\n' "$problems" >&2
  exit 1
fi

printf 'Checked %d entries against %d features: no problems.\n' \
  "${#entry_files[@]}" "${#features[@]}"
