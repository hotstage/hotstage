#!/usr/bin/env bash
# Build a padded copy of the base image, closer to a real runner image in
# size: the root filesystem grows to 96 GiB and about 49 GiB of real files
# (copies of host package trees) go under /opt/pad. The trees reach the guest as
# a tar archive attached read-only as a raw disk: 9p was far too slow for
# hundreds of thousands of small files (about 0.5 MB/s).
# Output: $HS_SPIKE_DIR/images/padded.raw (read-only). Needs no root.
# The trees are /usr (twice), /opt and ~/.rustup: public packages only.
set -euo pipefail

spike=${HS_SPIKE_DIR:-$HOME/hotstage-spike}
img=$spike/images
work=$spike/build-padded
[[ -e $img/padded.raw ]] && { echo "$img/padded.raw exists" >&2; exit 1; }
mkdir -p "$work"
rm -rf "${work:?}"/*

cp --reflink=always "$img/base.raw" "$work/disk.raw"
chmod 0644 "$work/disk.raw"
truncate -s 96G "$work/disk.raw"

# Files the user can't read (a few hundred under /usr) are skipped.
s=$SECONDS
tar -cf "$work/pad.tar" --one-file-system --ignore-failed-read --warning=no-failed-read \
  -C / usr opt -C "$HOME" .rustup 2>"$work/tar.err" || true
echo "pad.tar: $(du -h --apparent-size "$work/pad.tar" | cut -f1) in $((SECONDS - s)) s"

mkdir -p "$work/seed"
cat >"$work/seed/user-data" <<'EOF'
#cloud-config
runcmd:
  - [sh, -c, 'mkdir -p /opt/pad && date +%s >/opt/pad/.start']
  - [sh, -c, 'tar -xf /dev/disk/by-id/virtio-padtar -C /opt/pad 2>/dev/null; mv /opt/pad/usr /opt/pad/usr1; mv /opt/pad/.rustup /opt/pad/rustup; true']
  - [sh, -c, 'cp -a /opt/pad/usr1 /opt/pad/usr2; sync; date +%s >/opt/pad/.end']
  - [sh, -c, 'df -B1 / >/opt/pad/.df; du -sb /opt/pad >/opt/pad/.du; find /opt/pad -type f | wc -l >/opt/pad/.files']
  - [cloud-init, clean, --logs, --machine-id]
power_state:
  mode: poweroff
  timeout: 5400
  condition: true
EOF
printf 'instance-id: hs-padded-build\nlocal-hostname: hs-padded\n' >"$work/seed/meta-data"
mkfs.vfat -n CIDATA -C "$work/seed.img" 1024 >/dev/null
mcopy -i "$work/seed.img" "$work/seed/user-data" "$work/seed/meta-data" ::/

start=$(date +%s)
timeout --kill-after=60s 90m qemu-system-x86_64 \
  -machine q35,accel=kvm -cpu host -smp 8 -m 8G \
  -display none -monitor none -serial "file:$work/console.log" \
  -kernel "$img/kernel/vmlinuz" -initrd "$img/kernel/initrd.img" \
  -append "root=LABEL=cloudimg-rootfs ro console=ttyS0" \
  -drive "file=$work/disk.raw,format=raw,if=virtio" \
  -drive "file=$work/seed.img,format=raw,if=virtio" \
  -netdev user,id=n0 -device virtio-net-pci,netdev=n0 \
  -drive "file=$work/pad.tar,format=raw,if=none,id=pad,readonly=on" \
  -device virtio-blk-pci,drive=pad,serial=padtar \
  -device virtio-serial-pci -chardev null,id=hvc -device virtconsole,chardev=hvc
echo "padded build VM ran $(($(date +%s) - start)) s"
rm -f "$work/pad.tar"
mv "$work/disk.raw" "$img/padded.raw"
chmod 0444 "$img/padded.raw"
du -h --apparent-size "$img/padded.raw"; du -h "$img/padded.raw"
