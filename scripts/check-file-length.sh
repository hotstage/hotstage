#!/usr/bin/env bash
# Check that every handwritten text file in the repository is at most
# MAX_LINES lines long (CONTRIBUTING.md, "Pull requests").
#
# Usage: scripts/check-file-length.sh
#
# Checks every text file that git tracks, plus new files that are not
# ignored, so it gives the same answer locally as in CI. Files listed in
# scripts/file-length-exemptions.txt are skipped. Prints each file over the
# limit with its line count, and exits 1 if there are any.

set -euo pipefail

readonly MAX_LINES=500

repo_root=$(git rev-parse --show-toplevel)
cd "$repo_root"

readonly exemptions_file=scripts/file-length-exemptions.txt

# Read the exemption patterns: one path or shell glob per line, relative to
# the repository root. Blank lines and lines starting with "#" are ignored.
patterns=()
if [[ -f $exemptions_file ]]; then
  while IFS= read -r line || [[ -n $line ]]; do
    line=${line%%#*}
    line=${line#"${line%%[![:space:]]*}"}
    line=${line%"${line##*[![:space:]]}"}
    [[ -n $line ]] && patterns+=("$line")
  done <"$exemptions_file"
fi

is_exempt() {
  local file=$1 pattern
  for pattern in "${patterns[@]}"; do
    # Unquoted on purpose, so the pattern is matched as a glob.
    # shellcheck disable=SC2053
    [[ $file == $pattern ]] && return 0
  done
  return 1
}

checked=0
over=0
declare -A pattern_used=()

while IFS= read -r -d '' file; do
  # Skip deleted files that git still lists, symlinks and binary files.
  [[ -f $file && ! -L $file ]] || continue
  grep -Iq . "$file" || continue

  if is_exempt "$file"; then
    for pattern in "${patterns[@]}"; do
      # shellcheck disable=SC2053
      [[ $file == $pattern ]] && pattern_used[$pattern]=1
    done
    continue
  fi

  checked=$((checked + 1))
  # awk also counts a last line that has no newline at the end.
  lines=$(awk 'END { print NR }' "$file")
  if ((lines > MAX_LINES)); then
    printf '%s: %d lines (limit %d)\n' "$file" "$lines" "$MAX_LINES"
    over=$((over + 1))
  fi
done < <(git ls-files -z --cached --others --exclude-standard)

for pattern in "${patterns[@]}"; do
  if [[ -z ${pattern_used[$pattern]:-} ]]; then
    printf 'warning: exemption "%s" in %s matches no file\n' \
      "$pattern" "$exemptions_file" >&2
  fi
done

if ((over > 0)); then
  printf '\n%d file(s) over %d lines. Split them, or see docs/ci.md.\n' \
    "$over" "$MAX_LINES" >&2
  exit 1
fi

printf 'All %d checked files are at most %d lines.\n' "$checked" "$MAX_LINES"
