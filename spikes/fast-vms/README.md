# Spike: fast fresh VMs (P1-14)

Throwaway prototype for the RFC "Fast fresh VMs: container start-up speed with VM fidelity". It measures whether forking pre-booted VMs from a parked template gets Hotstage close to act's start-up speed while keeping one fresh VM per job and GitHub's unmodified runner. The results are in [results.md](results.md).

This is not Hotstage's VM manager. Nothing here is supported, and none of it is meant to be reused as is.

## What it does

- `host/build-base.sh` builds a base image once: the Ubuntu 26.04 cloud image (generic kernel), Docker from the Ubuntu archive, runner v2.339.0 unpacked but not configured, and the spike's guest agent. It then generalises the image (`cloud-init clean`, empty machine-id).
- `host/bench.py` times cold boots, builds and parks templates, and times clones. Every timestamp is taken on the host.
  - Variant A parks the template before the runner is configured.
  - Variant B parks it with an unmodified runner already listening under a template registration.
  - Each clone gets its identity after restore (`guest/hs-identity`) and its own just-in-time (JIT) runner config.
- `host/study.py` runs the uniqueness probe, the clone-versus-cold-boot state comparison, the density study, the B-recovery test, the shared-kernel-secrets check and the page-cache test. `host/diffstate.py` diffs the state.
- `host/act_bench.py` times act on the same host, cold and warm.
- `host/run-all.sh` runs every measurement in order, each under a hard time limit, and records the host's background load before each step.
- `host/disk.sh` compares per-job disks: btrfs reflink copies against qcow2 overlays, at spike size and padded to about 50 GB. `host/build-padded.sh` builds the padded image: it archives host package trees into a tar file and attaches it to a build VM as a read-only raw disk, which the guest unpacks into its root filesystem. Sharing the trees over 9p was tried first and was far too slow for hundreds of thousands of small files.
- `guest/` holds what goes into the image:
  - `hs-agent` answers the host over the virtio console, `/dev/hvc0`. The console survives snapshot and restore, unlike a network connection.
  - `hs-runner` starts the runner with a JIT config and reports when it is listening.
  - `hs-identity` is the uniqueness hook.
  - `hs-uniq` and `hs-state` are the probes.
  - `hs-workload` is a realistic job body.

## How the clones work, without root

- **QEMU:** the template's RAM is a file (`memory-backend-file,share=on`). It is parked with the `x-ignore-shared` migration capability, so only device state is written. Each clone maps the same file privately (`share=off,readonly=on`), so pages it doesn't write stay shared through the host page cache. This is the pattern in QEMU's `docs/system/vm-templating.rst`.
- **Cloud Hypervisor:** the template is snapshotted normally. Each clone is restored with `memory_restore_mode=copyonwrite`, which maps the snapshot's memory file privately. Each clone has its own snapshot folder: `memory-ranges` is hard-linked to the template's (same inode, so shared page cache), and `config.json` is edited to point at the clone's disk.
- **Networking:**
  - QEMU uses its built-in user-mode network.
  - Cloud Hypervisor needs a TAP device. Each VM runs in its own user and network namespace from `pasta --config-net` (`host/ch-netns.sh`), which creates the TAP and NATs it out. No host network device is created.
  - vhost-user networking (passt) would need shared guest memory, which rules out copy-on-write restore.
- **Disks:** each VM gets a btrfs reflink copy of the template's disk, or a qcow2 overlay in the disk test.

## Running it

Requirements: a Linux host with KVM, btrfs under `$HS_SPIKE_DIR` (default `~/hotstage-spike`), and these tools:

- QEMU, `qemu-img`, passt (for `pasta`), mtools, dosfstools and e2fsprogs;
- the static Cloud Hypervisor binaries in `$HS_SPIKE_DIR/bin`;
- act, for the baseline.

Downloads, and how each was verified, are listed in [results.md](results.md#versions-and-downloads).

```bash
python3 -m venv ~/hotstage-spike/venv        # standard library only
host/build-base.sh
export GH_TOKEN=...                          # repository admin, for JIT configs
export HS_SPIKE_REPO=owner/private-throwaway-repo
py=~/hotstage-spike/venv/bin/python
$py host/bench.py cold --backend qemu --runs 10
$py host/bench.py template --backend qemu --variant A
$py host/bench.py clone --backend qemu --variant A --runs 10
$py host/study.py density --backend qemu
host/run-all.sh                              # or everything, in order
```

The scripts register and remove a runner for every VM they start. Never point them at a repository that runs real workflows on self-hosted runners.
