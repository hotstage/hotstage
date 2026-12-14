#!/usr/bin/env bash
# Drive the throwaway repository for the protocol capture (unit P1-01).
#
#   tools/cases.sh create          create the private repository (stops if it
#                                  exists), set the dummy secret, push cases/
#   tools/cases.sh dispatch <wf>   start a workflow (e.g. features.yml); prints
#                                  the run id and logs it to raw/runs.jsonl
#   tools/cases.sh cancel <run>    cancel a run (REST "Cancel a workflow run")
#   tools/cases.sh rerun <run>     re-run its failed jobs
#   tools/cases.sh status <run>    one line per job: name, attempt, status
#   tools/cases.sh archive         archive the repository
#
# REST endpoints and fields as documented at docs.github.com, API version
# 2026-03-10, checked 2026-12-14. The dummy secret is random, kept in
# raw/secrets/dummy-secret (mode 0600) for the sanitiser, and passed to
# `gh secret set` on stdin, never on a command line.
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
proto=${HS_PROTO:-$HOME/hotstage-spike/protocol}
repo=${HS_CAPTURE_REPO:-hotstage/protocol-capture-spike}
raw=$proto/raw
api=(gh api -H "X-GitHub-Api-Version: 2026-03-10" -H "Accept: application/vnd.github+json")

[[ ${repo%%/*} != hotstage-reference ]] || { echo "never use hotstage-reference" >&2; exit 1; }
install -d -m 0700 "$raw" "$raw/secrets"

create() {
  if gh repo view "$repo" --json name >/dev/null 2>&1; then
    echo "$repo already exists; stopping" >&2
    exit 1
  fi
  local src=$proto/case-repo
  [[ ! -e $src ]] || { echo "$src exists; stopping" >&2; exit 1; }
  local secret=$raw/secrets/dummy-secret
  [[ ! -e $secret ]] || { echo "$secret exists; stopping" >&2; exit 1; }

  "${api[@]}" -X POST /orgs/"${repo%%/*}"/repos \
    -f name="${repo#*/}" -F private=true -F has_wiki=false -F has_projects=false \
    -f description="Throwaway repository for Hotstage unit P1-01 (runner protocol capture). Archived after use." \
    --jq '"created \(.full_name), private=\(.private)"'

  (umask 077 && head -c 32 /dev/urandom | base64 | tr -d '/+=\n' >"$secret")
  gh secret set HOTSTAGE_TEST_SECRET -R "$repo" <"$secret"

  mkdir -p "$src"
  cp -a "$here/../cases/." "$src/"
  printf '# protocol-capture-spike\n\nThrowaway workflows for Hotstage unit P1-01.\n' >"$src/README.md"
  git -C "$src" init -q -b main
  git -C "$src" config user.name "$(git -C "$here" config user.name)"
  git -C "$src" config user.email "$(git -C "$here" config user.email)"
  git -C "$src" add -A
  git -C "$src" commit -q -s -m "Add the P1-01 capture workflows"
  git -C "$src" push -q "git@github.com:$repo.git" main
  echo "pushed $(git -C "$src" rev-parse HEAD) to $repo"
}

dispatch() {
  local wf=$1 run
  run=$("${api[@]}" -X POST "/repos/$repo/actions/workflows/$wf/dispatches" -f ref=main --jq .workflow_run_id)
  printf '{"workflow":"%s","run_id":%s,"t":%s,"action":"dispatch"}\n' "$wf" "$run" "$(date +%s.%N)" >>"$raw/runs.jsonl"
  echo "$run"
}

cancel() {
  "${api[@]}" -X POST "/repos/$repo/actions/runs/$1/cancel" --silent
  printf '{"run_id":%s,"t":%s,"action":"cancel"}\n' "$1" "$(date +%s.%N)" >>"$raw/runs.jsonl"
  echo "cancel requested for run $1"
}

rerun() {
  "${api[@]}" -X POST "/repos/$repo/actions/runs/$1/rerun-failed-jobs" --silent
  printf '{"run_id":%s,"t":%s,"action":"rerun-failed-jobs"}\n' "$1" "$(date +%s.%N)" >>"$raw/runs.jsonl"
  echo "re-run of failed jobs requested for run $1"
}

status() {
  "${api[@]}" "/repos/$repo/actions/runs/$1/jobs?filter=all&per_page=100" \
    --jq '.jobs[] | "\(.name)\ta\(.run_attempt)\t\(.status)\t\(.conclusion // "-")\t\(.runner_name // "-")"'
}

archive() {
  "${api[@]}" -X PATCH "/repos/$repo" -F archived=true --jq '"\(.full_name) archived=\(.archived)"'
}

cmd=${1:-}
shift || true
case $cmd in
  create | archive) "$cmd" ;;
  dispatch | cancel | rerun | status) "$cmd" "$@" ;;
  *) sed -n '2,13p' "$0" >&2; exit 2 ;;
esac
