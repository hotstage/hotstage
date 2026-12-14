# Spike results: fast fresh VMs (P1-14)

Measured on 14 December 2026 between 01:02 and 02:04 EST. The raw results are in [`results/`](results/). Times are in seconds, median / p95, over 10 runs unless stated. The RFC "Fast fresh VMs" interprets them in its own pull request; this file records what was run and what came out.

## Versions and downloads

| Item | Version | How it was obtained and verified |
| --- | --- | --- |
| Host | Arch Linux, kernel 7.3.8-arch1-1, AMD Ryzen 9 5900X (24 threads), 64 GB RAM, btrfs `/home` | n/a |
| QEMU, `qemu-img` | 11.1.4 | Arch package |
| Cloud Hypervisor | v55.0, `cloud-hypervisor-static` and `ch-remote-static` | GitHub release assets. SHA-256 `ce7133bf535ed5a4e2a63ea1f26025445a5b1241f73ddfb81ff2fbcb2e803a59` and `2a77651c6a628a5a0edf9ec07b79a2996104577662489ec670ae65511f17ba69`, matching the digests GitHub's release API lists for the assets |
| passt / pasta | 2026_10_02.cba3570 | Arch package |
| act | 0.2.99 | Arch package |
| act image | `catthehacker/ubuntu:act-latest`, `sha256:db781e887cc8caf5b0bc42ae9b8101b2a882c8fd1c29070b64d73b3cd5a7fd39`, 1,657,796,712 bytes | pulled by act |
| Docker (host) | 29.10.1 | Arch package |
| Ubuntu cloud image | 26.04 server cloudimg amd64, release 20261129 | `cloud-images.ubuntu.com`. `SHA256SUMS.gpg` verified with GnuPG against Canonical's cloud image signing key, fingerprint `D2EB44626FDDC30B513D5BB71A5D6C4C7DB87C81`, then the image's SHA-256 `28e6cfe70a195c262710462f8047639f7948b48adcb4a3f1417fe1a53850ab6d` matched `SHA256SUMS` |
| actions/runner | v2.339.0, `actions-runner-linux-x64-2.339.0.tar.gz` | GitHub release. SHA-256 `f0838d46be1acab720e7d01fdb60ff7b3b5b6c763c3de9d045aadfcbbb4a1599` matched the hash in the release notes |
| Guest kernel | `linux-image-7.0.0-44-generic` 7.0.0-44.44 (generic flavour, through `linux-virtual`) | Ubuntu archive, at image build |
| Guest packages | docker.io 29.1.3-0ubuntu4.1, containerd 2.2.2-0ubuntu1.2, chrony 4.8-2ubuntu1, systemd 259, cloud-init 26.2 | Ubuntu archive, at image build |
| Python | 3.13.14 in a venv made with uv 0.13.13; standard library only | n/a |

## Guest and VM settings

- **Guest size:** 4 vCPU and 16 GiB RAM, GitHub's public-repository Linux runner size. Disk: 24 GiB raw (4.36 GB allocated).
- **QEMU:** `-machine q35,accel=kvm -cpu host`, direct kernel boot. Networking is user-mode. Clones get `-device vmgenid` with a new GUID.
- **Cloud Hypervisor:** a PVH `vmlinux` extracted from the image's kernel. A TAP device in a per-VM user and network namespace from `pasta --config-net`, with a fixed gateway MAC address. Restore uses `memory_restore_mode=copyonwrite`.
- **Kernel:** the generic flavour was used. Ubuntu builds `CONFIG_VMGENID` as a module in it. Launchpad publishes no `linux-kvm` source for 26.04, so the other flavour couldn't be checked. The docs found say nothing about snapshot or VMGenID behaviour differing between flavours.

## Commands

Everything ran through `host/run-all.sh`, which wraps each step in `timeout` and writes the host's load before it to `results/host-load.txt`:

```bash
export GH_TOKEN=$(gh auth token)     # admin on the throwaway repository
host/run-all.sh act cold clone density coldmem uniq state jobs brecover disk
host/run-all.sh clone density coldmem jobs     # re-run of the steps under load, and the jobs
host/run-all.sh secrets
host/build-padded.sh
host/run-all.sh disk pagecache                 # pagecache failed twice first; see below
venv/bin/python host/diffstate.py ~/hotstage-spike/runs/results/state-qemu   # and state-ch
```

The step names map to these commands. `$py` is the venv's Python.

| Step | Command |
| --- | --- |
| act | `$py act_bench.py ../act/{trivial,realistic} <label> --runs 10 [--cold, 3 runs] [--no-pull]` |
| cold | `$py bench.py cold --backend {qemu,ch} --runs 10` |
| clone | `$py bench.py clone --backend {qemu,ch} --variant {A,B} --runs 10` |
| density | `$py study.py density --backend {qemu,ch}` (1, 2, 4, 8 clones; workload at 1 and 8) |
| coldmem | `$py study.py cold-mem --backend {qemu,ch}` |
| uniq | `$py study.py uniq --backend {qemu,ch}` |
| state | `$py study.py state --backend {qemu,ch}` |
| secrets | `$py study.py secrets --backend {qemu,ch}` |
| jobs | `$py bench.py job --backend {qemu,ch} --variant {A,B,cold}` (one dispatch each) |
| brecover | `$py study.py brecover --backend {qemu,ch}` |
| disk | `./disk.sh <image> <label>` |
| pagecache | `$py study.py pagecache --image padded.raw` |

Templates were built before the run with `$py bench.py template --backend {qemu,ch} --variant {A,B}`. They were parked about 1.7 hours before the clone measurements, so the clones' clock figures include that gap.

## Background load

The host also runs a desktop session, a 4 GB QEMU VM that isn't part of this spike, and four containers. They used about 19 GB of RAM and 6.9 to 8.0 GB of swap throughout. The 1-minute load average before each step was 1 to 6, with two exceptions:

- **01:02:** the first act step started while an earlier job was finishing (15-minute average 35, 1-minute 1.2).
- **01:12 to 01:17:** another job (about 110 parallel `aws` CLI processes) raised the load to 70. The steps it touched were `clone-ch-A` (one run), `clone-ch-B`, `density-qemu`, `density-ch` and `coldmem-qemu`. They were re-run on a quiet host from 01:35 (load 0.8), and only the re-runs are used below. The first pass is kept in `results/first-pass/`.

`results/host-load.txt` has the load average and memory before every step.

## act

| Case | First step | Job done |
| --- | --- | --- |
| trivial, cold (image removed and pulled; 3 runs) | 22.69 / 23.21 | 22.99 / 23.51 |
| trivial, warm | 0.78 / 0.86 | 1.09 / 1.18 |
| trivial, warm, `--pull=false` | 0.41 / 0.43 | 0.73 / 0.77 |
| realistic, cold (image and actions fetched; 3 runs) | 38.24 / 41.30 | 39.83 / 42.97 |
| realistic, warm | 1.30 / 1.36 | 2.94 / 3.02 |
| realistic, warm, `--pull=false` | 0.95 / 1.00 | 2.60 / 2.64 |

## Cold boot to runner listening

| Backend | Agent | Network online | Docker active | Listening |
| --- | --- | --- | --- | --- |
| QEMU | 5.44 / 5.52 | 6.51 / 6.58 | 7.92 / 8.13 | 8.70 / 8.87 |
| Cloud Hypervisor | 5.00 / 6.01 | 6.26 / 8.28 | 7.88 / 11.70 | 8.83 / 12.59 |

A QEMU boot read 492 MiB and wrote 13 MiB on the root disk.

## Templates

| Template | Boot to parked | Park | Files |
| --- | --- | --- | --- |
| QEMU A / B | 10.4 / 11.1 | 0.095 / 0.088 | 644 KB state; 16 GiB sparse memory file, 1.5 GB used |
| Cloud Hypervisor A / B | 8.9 / 9.0 | 11.5 / 4.3 | 16 GiB `memory-ranges`, all written; 97 KB state |

These were built under heavier load, before the quiet-host run.

## Clone, restore request to runner listening (quiet-host re-run)

| Backend, variant | Disk reflink | Restored | Agent | Hook done | Listening |
| --- | --- | --- | --- | --- | --- |
| QEMU, A | 0.12 | 0.056 / 0.057 | 0.10 / 0.11 | 0.46 / 0.68 | 2.65 / 2.96 |
| QEMU, B | 0.12 | 0.056 / 0.059 | 0.10 / 0.11 | 0.42 / 0.55 | 3.02 / 3.09 |
| Cloud Hypervisor, A | 0.12 | n/a | 0.17 / 0.20 | 0.51 / 0.70 | 2.82 / 3.11 |
| Cloud Hypervisor, B | 0.12 | n/a | 0.19 / 0.20 | 0.59 / 0.70 | 3.20 / 3.39 |

## Real jobs

Repository `hotstage/vm-fork-spike` (private, archived after the spike), workflow `spike.yml`, 5 dispatches out of the 10 allowed. A first attempt at the five dispatches was rejected by GitHub with HTTP 422 before any run was created: the scripts deleted the runner's registration too early. The fix is in `bench.py` (`keep_runner`).

| Runner | Run id | Result | Listening | Dispatch to done |
| --- | --- | --- | --- | --- |
| QEMU clone A | 49229393792 | success | 2.65 | 9.30 |
| Cloud Hypervisor clone A | 49229436592 | success | 2.86 | 9.56 |
| QEMU clone B | 49229480704 | success | 3.13 | 9.47 |
| Cloud Hypervisor clone B | 49229528478 | success | 3.18 | 9.94 |
| QEMU cold boot | 49229592966 | success | 8.52 | 9.25 |

## B-recovery: two clones keeping the template's runner

- **QEMU:** one clone recreated its expired session and was online from about 108 s. The other retried "A session for this runner already exists" every 30 s until the end, 300 s.
- **Cloud Hypervisor:** one clone recovered after two conflicts. The other's runner exited.

## Density (quiet-host re-run)

| Backend | Clones | Listening | PSS idle | Shared | Private | PSS after workload | Workload |
| --- | --- | --- | --- | --- | --- | --- | --- |
| QEMU | 1 | 2.55 | 487 MiB | 12 MiB | 161 MiB | 1,219 MiB | 14.7 s |
| QEMU | 2 | 2.47 to 2.47 | 657 MiB | 660 MiB | 323 MiB | | |
| QEMU | 4 | 2.59 to 2.92 | 992 MiB | 1,338 MiB | 652 MiB | | |
| QEMU | 8 | 2.63 to 3.01 | 1,654 MiB | 2,698 MiB | 1,305 MiB | 6,202 MiB | 22.4 s |
| Cloud Hypervisor | 1 | 2.94 | 1,155 MiB | 0 | 752 MiB | 2,248 MiB | 17.2 s |
| Cloud Hypervisor | 2 | 2.97 to 3.09 | 1,941 MiB | 768 MiB | 1,541 MiB | | |
| Cloud Hypervisor | 4 | 3.39 to 3.56 | 3,550 MiB | 1,583 MiB | 3,135 MiB | | |
| Cloud Hypervisor | 8 | 3.91 to 5.55 | 6,883 MiB | 3,047 MiB | 6,447 MiB | 12,216 MiB | 27.0 s |

Cold-booted VM: QEMU 1,515 MiB idle, 2,005 MiB after the workload; Cloud Hypervisor 1,378 and 1,820 MiB. A QEMU clone's workload read 41 MiB and wrote 275 MiB on its disk.

## Uniqueness, clock and shared secrets

- **Kernel RNG:** "crng reseeded due to virtual machine fork" was logged in every clone at restore. RNG output differed between clones without the hook.
- **Hook:** made machine-id, hostname and SSH host keys unique in 0.40 s (QEMU) and 0.31 s (Cloud Hypervisor).
- **Not changed by the hook:** `boot_id`, MAC and IP address, cloud-init instance ID and Docker engine ID. Docker's engine ID is identical between cold boots too.
- **Clock, QEMU:** 6,082 s behind at restore. Still behind after 60 s without the hook; 0.021 s off with it.
- **Clock, Cloud Hypervisor:** within 0.3 s at restore; 0.32 s off after 60 s without the hook, 0.021 to 0.025 s with it. Its uptime includes the parked time.
- **Shared kernel secrets:** the TCP Fast Open server key and `boot_id` were identical in two clones of one template, on both backends.

## Clone versus cold boot

Diffs are in `results/state-{qemu,ch}/diff.json`. Beyond the noise between two cold boots, the only differences were:

- `systemd-hostnamed` running in clones, started by the hook;
- in Cloud Hypervisor clones, `apt-daily-upgrade` and `fwupd` runs that came due while the template was parked;
- in variant B, `snapd` not yet started and tmpfs and MemTotal sizes 4 KB smaller.

Packages (686), kernel command line, modules, mounts, network and `/etc` matched.

## Disk

| Image | Per-job disk | Create | Space |
| --- | --- | --- | --- |
| spike, 4.36 GB allocated, 14,660 extents | btrfs reflink | 106 ms (245 ms with `sync -f`) | 0 exclusive |
| spike | qcow2 overlay | 33 ms | 197 KB |

| padded, 59.5 GB allocated, 28,068 extents | btrfs reflink | 195 ms (343 ms with `sync -f`) | 0 exclusive |
| padded | qcow2 overlay | 45 ms | 198 KB |

The padded image is the base grown to 96 GiB, with 52 GB of real files under `/opt/pad`: a host's `/usr` twice, `/opt` and `~/.rustup`, about 815,000 files counted in the source trees. Building it took 75 s for the tar archive and 173 s for the build VM.

**Page cache** (`study.py pagecache`): two QEMU VMs on the padded image, from a cold host cache, each read the same 4.25 GB tree at once.

| Per-job disk | Host `Cached` growth | Read time |
| --- | --- | --- |
| btrfs reflink copies | +5,278 MiB | 21.5 s |
| qcow2 overlays of one raw image | +3,250 MiB | 20.7 s |

## Problems found while running the spike

- **Leaked secrets:**
  - an early version printed a JIT config in an error message; that registration was deleted at once;
  - the B-recovery step stored the template runner's command line, which holds its JIT config. Both template registrations were deleted, the stored copies redacted, and the script fixed to record a process count.
- **Long lines to the guest:** lines over 4 KiB to the guest's console were corrupted. Payloads are now sent in 1,000-character chunks.
- **Stale ARP entry:** a clone whose gateway MAC changes waits about 10 s on its first DNS lookup. Cloud Hypervisor's TAP now has a fixed MAC, and the hook flushes the neighbour cache.
- **QEMU read-only memory:** a QEMU clone with a read-only memory backend needs `rom=off`, or the guest gets its RAM as ROM and fails.
- **Cloud Hypervisor networking:** vhost-user networking (passt) needs shared memory and so can't be used with copy-on-write restore.
- **Padded build over 9p:** copying the padding trees over 9p ran at about 0.5 MB/s; a tar archive on a raw disk replaced it.
- **Page-cache step:** it failed twice before it ran. First `run-all.sh` didn't pass `--backend`. Then the step sent its first command before the guest agent had said hello, so the guest dropped it. Both are fixed.
- **Queued re-run:** a wait loop for the re-run matched its own command line and would never have started it; it was stopped and the re-run started by hand.
