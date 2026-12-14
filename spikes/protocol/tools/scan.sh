#!/usr/bin/env bash
# Run both secret scans for the protocol capture (unit P1-01).
#
#   tools/scan.sh             before committing: (a) the sanitiser's
#                             known-value check over fixtures/, and (b)
#                             gitleaks over spikes/protocol/
#   tools/scan.sh --history   before pushing: also gitleaks over every
#                             commit on this branch (main..HEAD)
#
# gitleaks must be an official release binary whose checksum you verified
# (README.md, "Versions"); set GITLEAKS to its path. Findings are printed
# redacted. Exits non-zero if either scan finds anything.
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
spike=$(cd "$here/.." && pwd)
repo=$(git -C "$spike" rev-parse --show-toplevel)
proto=${HS_PROTO:-$HOME/hotstage-spike/protocol}
gitleaks=${GITLEAKS:-$proto/toolchain/gitleaks/gitleaks}
sanitise=${SANITISE:-$proto/toolchain/bin/sanitise}
status=0

echo "== (a) known-value check: every credential the sanitiser found, against fixtures/"
"$sanitise" -raw "$proto/raw" -out "$spike/fixtures" -check-only || status=1

echo "== (b) gitleaks $("$gitleaks" version) over spikes/protocol/"
"$gitleaks" dir "$spike" --no-banner --redact --exit-code 1 || status=1

if [[ ${1:-} == --history ]]; then
  base=$(git -C "$repo" merge-base origin/main HEAD)
  echo "== (b) gitleaks over the branch history, $(git -C "$repo" rev-list --count "$base..HEAD") commits since $(git -C "$repo" rev-parse --short "$base")"
  "$gitleaks" git "$repo" --no-banner --redact --exit-code 1 --log-opts="$base..HEAD" || status=1
fi

if ((status)); then
  echo "SCAN FAILED: fix the sanitiser or the files before committing or pushing" >&2
else
  echo "both scans clean"
fi
exit "$status"
