#!/usr/bin/env bash
# run-all.sh [step...]: run the spike's measurements in order, timing-critical
# ones first, each under a hard time limit. With no arguments, runs every step.
# Logs to $HS_SPIKE_DIR/runs/run-all.log; results to runs/results/.
# Needs GH_TOKEN (or a logged-in gh) for the JIT runner configs.
set -euo pipefail

cd "$(dirname "$0")"
spike=${HS_SPIKE_DIR:-$HOME/hotstage-spike}
py=$spike/venv/bin/python
log=$spike/runs/run-all.log
res=$spike/runs/results
mkdir -p "$res"
export GH_TOKEN=${GH_TOKEN:-$(gh auth token)}

snapshot() {
  {
    echo "== $1 $(date -Is)"
    uptime
    free -m
    echo "-- top CPU"
    ps -eo pid,pcpu,rss,comm --sort=-pcpu | head -8
    echo "-- top RSS"
    ps -eo pid,pcpu,rss,comm --sort=-rss | head -8
  } >>"$res/host-load.txt"
}

step() {
  local name=$1 limit=$2
  shift 2
  snapshot "$name"
  echo "== $(date -Is) start $name" | tee -a "$log"
  local s=$SECONDS rc=0
  timeout --kill-after=60s "$limit" "$@" >>"$log" 2>&1 || rc=$?
  echo "== $(date -Is) end $name rc=$rc $((SECONDS - s))s" | tee -a "$log"
}

versions() {
  {
    date -Is
    uname -r
    lscpu | grep -E 'Model name|^CPU\(s\)'
    qemu-system-x86_64 --version | head -1
    "$spike/bin/cloud-hypervisor" --version
    act --version
    docker --version
    passt --version | head -1
    cat "$spike/images/kernel/kernel-release"
    grep -E '^(docker.io|containerd|chrony|linux-image-[0-9])' "$spike/images/kernel/dpkg.txt"
  } >"$res/versions.txt"
}

all=(act cold clone density coldmem uniq state secrets jobs brecover disk pagecache)
steps=("$@")
[[ ${#steps[@]} -eq 0 ]] && steps=("${all[@]}")
versions

for s in "${steps[@]}"; do
  case $s in
    act)
      step act-trivial-cold 10m "$py" act_bench.py ../act/trivial trivial-cold --runs 3 --cold
      step act-trivial-warm 5m "$py" act_bench.py ../act/trivial trivial-warm --runs 10
      step act-trivial-nopull 5m "$py" act_bench.py ../act/trivial trivial-nopull --runs 10 --no-pull
      step act-realistic-cold 10m "$py" act_bench.py ../act/realistic realistic-cold --runs 3 --cold
      step act-realistic-warm 10m "$py" act_bench.py ../act/realistic realistic-warm --runs 10
      step act-realistic-nopull 10m "$py" act_bench.py ../act/realistic realistic-nopull --runs 10 --no-pull
      ;;
    cold)
      for b in qemu ch; do step "cold-$b" 15m "$py" bench.py cold --backend "$b" --runs 10; done
      ;;
    clone)
      for b in qemu ch; do for v in A B; do
        step "clone-$b-$v" 10m "$py" bench.py clone --backend "$b" --variant "$v" --runs 10
      done; done
      ;;
    density)
      for b in qemu ch; do step "density-$b" 40m "$py" study.py density --backend "$b"; done
      ;;
    coldmem)
      for b in qemu ch; do step "coldmem-$b" 15m "$py" study.py cold-mem --backend "$b"; done
      ;;
    uniq)
      for b in qemu ch; do step "uniq-$b" 10m "$py" study.py uniq --backend "$b"; done
      ;;
    state)
      for b in qemu ch; do step "state-$b" 15m "$py" study.py state --backend "$b"; done
      ;;
    jobs)
      # Five workflow_dispatch runs in all (the brief allows ten).
      for x in "qemu A" "ch A" "qemu B" "ch B" "qemu cold"; do
        read -r b v <<<"$x"
        step "job-$b-$v" 15m "$py" bench.py job --backend "$b" --variant "$v"
      done
      ;;
    secrets)
      for b in qemu ch; do step "secrets-$b" 5m "$py" study.py secrets --backend "$b"; done
      ;;
    brecover)
      for b in qemu ch; do step "brecover-$b" 15m "$py" study.py brecover --backend "$b"; done
      ;;
    disk)
      step disk-base 10m ./disk.sh "$spike/images/base.raw" base
      [[ -f $spike/images/padded.raw ]] && step disk-padded 20m ./disk.sh "$spike/images/padded.raw" padded
      ;;
    pagecache)
      [[ -f $spike/images/padded.raw ]] && step pagecache 30m "$py" study.py pagecache --backend qemu --image padded.raw
      ;;
    *) echo "unknown step $s" >&2; exit 2 ;;
  esac
done
snapshot end
