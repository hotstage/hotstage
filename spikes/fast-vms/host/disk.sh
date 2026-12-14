#!/usr/bin/env bash
# disk.sh <raw image> <label>: make 10 per-job disks from one image as btrfs
# reflink copies and 10 as qcow2 overlays. Records the time for each, the
# time for a filesystem sync after the reflinks (btrfs commits the cloned
# extents then), the space each kind uses, and the image's extent count.
# Output: $HS_SPIKE_DIR/runs/results/disk-<label>.txt. Needs no root.
set -euo pipefail

img=$1
label=$2
spike=${HS_SPIKE_DIR:-$HOME/hotstage-spike}
d=$spike/runs/disk-$label
out=$spike/runs/results/disk-$label.txt
mkdir -p "$d" "$(dirname "$out")"
rm -f "${d:?}"/*

ms() { echo $((($(date +%s%N) - $1) / 1000000)); }

{
  echo "image=$img"
  echo "apparent_bytes=$(stat -c %s "$img")"
  echo "allocated_bytes=$(($(stat -c %b "$img") * $(stat -c %B "$img")))"
  echo "extents=$(filefrag "$img" | awk '{print $2}')"
  echo "loadavg=$(cut -d' ' -f1-3 /proc/loadavg)"
  for i in $(seq 1 10); do
    t=$(date +%s%N)
    cp --reflink=always "$img" "$d/r$i.raw"
    echo "reflink_ms=$(ms "$t")"
  done
  t=$(date +%s%N)
  sync -f "$d"
  echo "reflink_sync_ms=$(ms "$t")"
  for i in $(seq 1 10); do
    t=$(date +%s%N)
    qemu-img create -q -f qcow2 -F raw -b "$img" "$d/q$i.qcow2"
    echo "qcow2_ms=$(ms "$t")"
  done
  btrfs filesystem du -s --raw "$d"/r1.raw "$d"/r10.raw | tail -2 |
    awk '{print "reflink_btrfs_du total=" $1 " exclusive=" $2 " shared=" $3}'
  echo "qcow2_file_bytes=$(stat -c %s "$d/q1.qcow2") qcow2_allocated=$(du -B1 "$d/q1.qcow2" | cut -f1)"
} | tee "$out"
rm -f "${d:?}"/*
rmdir "$d"
