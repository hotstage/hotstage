#!/usr/bin/env bash
# Build the spike's base image once: the verified Ubuntu 26.04 cloud image,
# booted under QEMU with a NoCloud seed, set up by guest/user-data-build.yaml,
# generalised and powered off. Output, under $HS_SPIKE_DIR/images:
#   base.raw       raw disk, read-only (chmod 0444)
#   kernel/        vmlinuz, initrd.img, cmdline, kernel-release, dpkg.txt
# Needs no root. Inputs (verified by hand, see results.md): the cloud image
# and the runner tarball in $HS_SPIKE_DIR/dl.
set -euo pipefail

here=$(cd "$(dirname "$0")/.." && pwd)
spike=${HS_SPIKE_DIR:-$HOME/hotstage-spike}
dl=$spike/dl
out=$spike/images
work=$spike/build
disk_size=${HS_DISK_SIZE:-24G}

cloudimg=$dl/ubuntu-26.04-server-cloudimg-amd64.img
runner=$dl/actions-runner-linux-x64-2.339.0.tar.gz
for f in "$cloudimg" "$runner"; do
  [[ -f $f ]] || { echo "missing $f" >&2; exit 1; }
done
if [[ -e $out/base.raw ]]; then
  echo "$out/base.raw already exists; remove it to rebuild" >&2
  exit 1
fi
mkdir -p "$out" "$work"
rm -rf "${work:?}"/*

echo "== converting the cloud image to raw, $disk_size"
qemu-img convert -f qcow2 -O raw "$cloudimg" "$work/disk.raw"
truncate -s "$disk_size" "$work/disk.raw"

echo "== seed (NoCloud, vfat) and payload (ext4) disks"
mkdir -p "$work/seed"
cp "$here/guest/user-data-build.yaml" "$work/seed/user-data"
printf 'instance-id: hs-base-build\nlocal-hostname: hs-base\n' >"$work/seed/meta-data"
mkfs.vfat -n CIDATA -C "$work/seed.img" 2048 >/dev/null
mcopy -i "$work/seed.img" "$work/seed/user-data" "$work/seed/meta-data" ::/

mkdir -p "$work/payload/guest" "$work/payload/out"
cp "$here"/guest/hs-* "$work/payload/guest/"
cp "$runner" "$work/payload/"
mkfs.ext4 -q -L HSPAYLOAD -d "$work/payload" "$work/payload.img" 512M

echo "== booting the build VM (log: $work/console.log)"
start=$(date +%s)
timeout --kill-after=60s 30m qemu-system-x86_64 \
  -machine q35,accel=kvm -cpu host -smp 4 -m 4G \
  -display none -monitor none -serial "file:$work/console.log" \
  -drive "file=$work/disk.raw,format=raw,if=virtio" \
  -drive "file=$work/seed.img,format=raw,if=virtio" \
  -drive "file=$work/payload.img,format=raw,if=virtio" \
  -netdev user,id=n0 -device virtio-net-pci,netdev=n0 \
  -device virtio-serial-pci -chardev null,id=hvc -device virtconsole,chardev=hvc
echo "== build VM powered off after $(($(date +%s) - start)) s"

mkdir -p "$out/kernel"
debugfs -R "rdump /out $work" "$work/payload.img" >/dev/null 2>&1
cp "$work"/out/* "$out/kernel/"
for f in vmlinuz initrd.img cmdline kernel-release dpkg.txt; do
  [[ -s $out/kernel/$f ]] || { echo "build failed: no $f from the guest; see $work/console.log" >&2; exit 1; }
done
mv "$work/disk.raw" "$out/base.raw"
chmod 0444 "$out/base.raw"
echo "== base image: $out/base.raw (kernel $(cat "$out/kernel/kernel-release"))"
