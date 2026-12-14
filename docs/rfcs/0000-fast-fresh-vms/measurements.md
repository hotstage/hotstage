# Measurements from the spike

Supporting material for [RFC 0000: Fast fresh VMs](../0000-fast-fresh-vms.md). The spike's scripts, raw results, exact commands and download checksums are in [`spikes/fast-vms/`](https://github.com/hotstage/hotstage/tree/5031a8d09b06321560831801148338a6c4f7061a/spikes/fast-vms), described in its [`results.md`](https://github.com/hotstage/hotstage/blob/5031a8d09b06321560831801148338a6c4f7061a/spikes/fast-vms/results.md). This file summarises them for the RFC. All times are in seconds, median / p95, over 10 runs unless stated.

## Test host

| Item | Value |
| --- | --- |
| CPU | AMD Ryzen 9 5900X, 12 cores, 24 threads |
| Memory | 64 GB; about 19 GB in use by other work and 6.9 to 8.0 GB of swap in use throughout |
| Host kernel | Linux 7.3.8 (Arch Linux) |
| Storage | btrfs `/home` for images and snapshots |
| Backends | QEMU 11.1.4; Cloud Hypervisor v55.0 (static release binary) |
| act | 0.2.99, image `catthehacker/ubuntu:act-latest` (1.66 GB) |
| Guest | Ubuntu 26.04 cloud image (release 20261129), kernel `linux-image-7.0.0-44-generic` (the generic flavour, through `linux-virtual`), Docker 29.1.3, chrony 4.8, systemd 259, runner v2.339.0 |
| Guest size | 4 vCPU, 16 GiB RAM, 24 GiB disk (4.36 GB allocated): GitHub's public-repository Linux runner size |

Background load was recorded before every step. The host was quiet (1-minute load 1 to 6) for every timing below, except where marked. From 01:12 to 01:17 another job (about 110 parallel `aws` CLI processes) pushed the load to 70. The steps it touched were run again on a quiet host, and only the re-runs are used here. The loaded first pass is kept in the spike's results.

## act on the same host

| Case | First step starts | Job done |
| --- | --- | --- |
| Trivial job, cold: image pulled, 3 runs | 22.69 / 23.21 | 22.99 / 23.51 |
| Trivial job, warm (act's default `--pull=true` check) | 0.78 / 0.86 | 1.09 / 1.18 |
| Trivial job, warm, `--pull=false` | 0.41 / 0.43 | 0.73 / 0.77 |
| Realistic job, cold: image and actions fetched, 3 runs | 38.24 / 41.30 | 39.83 / 42.97 |
| Realistic job, warm | 1.30 / 1.36 | 2.94 / 3.02 |
| Realistic job, warm, `--pull=false` | 0.95 / 1.00 | 2.60 / 2.64 |

The trivial job has three `run` steps. The realistic job runs `actions/checkout`, `actions/setup-python` (3.13), a `pip install` and 50 pytest cases. act's warm start is a `docker exec` into a container created from an image on disk. Half of its 0.8 s is the registry check for a newer image.

## Cold boot

From VM create to each milestone:

| Backend | Guest agent answers | Network online | Docker active | Runner listening |
| --- | --- | --- | --- | --- |
| QEMU | 5.44 / 5.52 | 6.51 / 6.58 | 7.92 / 8.13 | **8.70 / 8.87** |
| Cloud Hypervisor | 5.00 / 6.01 | 6.26 / 8.28 | 7.88 / 11.70 | **8.83 / 12.59** |

A QEMU cold boot reads 492 MiB from the root disk and writes 13 MiB (QEMU block statistics). That is 11% of the image's 4.36 GB allocated.

## Template and clone

**Template build**, once per image version per machine: a cold boot (8.9 to 11.1 s here, under more load), waiting for cloud-init and Docker, warming the caches, then parking:

| Backend | Park time | Template files on disk |
| --- | --- | --- |
| QEMU (`x-ignore-shared`) | 0.09 | 644 KB device state + a 16 GiB sparse memory file (1.5 GB used) |
| Cloud Hypervisor (snapshot) | 4.3 to 11.5 | 16 GiB `memory-ranges` (all of it written) + 97 KB state |

**Clone**, from the restore request to each milestone. Both variants inject a unique JIT config after restore:

| Backend, variant | Disk copy | Guest restored | Agent answers | Identity hook done | Runner listening |
| --- | --- | --- | --- | --- | --- |
| QEMU, A: parked before the runner | 0.12 | 0.056 / 0.057 | 0.10 / 0.11 | 0.46 / 0.68 | **2.65 / 2.96** |
| QEMU, B: parked with the runner running | 0.12 | 0.056 / 0.059 | 0.10 / 0.11 | 0.42 / 0.55 | 3.02 / 3.09 |
| Cloud Hypervisor, A | 0.12 | n/a | 0.17 / 0.20 | 0.51 / 0.70 | **2.82 / 3.11** |
| Cloud Hypervisor, B | 0.12 | n/a | 0.19 / 0.20 | 0.59 / 0.70 | 3.20 / 3.39 |

The disk copy is a btrfs reflink of the template's disk and is done before the restore starts. Cloud Hypervisor's restore and resume are one command, so it reports no separate "restored" time.

**Where the clone's time goes** (QEMU, variant A): restore 0.06 s, agent 0.04 s, identity hook 0.36 s (SSH key generation is 0.27 s of it), then **2.2 s for the unmodified runner** to start, read its JIT config and create its session with GitHub. That last part is the same in a cold boot. A clone has removed everything else: the boot and the cold caches.

**Variant B** is 0.35 to 0.4 s slower on both backends, because each clone must stop the parked runner before starting one with its own identity. When the parked runner is kept instead, two clones share one identity: in the [B-recovery test](#variant-b-with-the-template-runner-kept), only one of two ever worked.

### Variant B with the template runner kept

Two clones from each variant B template, keeping the template's runner, watched for 300 s with GitHub's runner status polled every 15 s:

- **QEMU:** clone 0's first poll returned "Runner session is invalid", because the template's session had expired while parked. It created a new session in 2 s, and GitHub showed the runner online from about 108 s. Clone 1 got "A session for this runner already exists" every 30 s for the whole test.
- **Cloud Hypervisor:** clone 0 hit two session conflicts and then created a session. Clone 1's runner gave up and exited.

## Uniqueness

Three concurrent clones per backend, probed at restore, after the identity hook and 60 s later. Clone 0 had no hook. Two cold boots were the reference.

| Item | At restore (all clones) | After the hook | Cold boots |
| --- | --- | --- | --- |
| Kernel RNG | Different in every clone: "crng reseeded due to virtual machine fork" logged at restore, hook or not | Different | Different |
| machine-id | Template's | Unique | Unique |
| Hostname | Template's | Unique | Unique |
| SSH host keys | Template's | Unique | Unique |
| `boot_id` | Template's | **Template's** | Unique |
| MAC and IP address | Template's | Template's | Same (fixed by the spike's network setup) |
| cloud-init instance ID | Template's | Template's | Unique |
| Docker engine ID | Template's | Template's | **Same**: baked into the image at build time |

**Clock:**

| | QEMU | Cloud Hypervisor |
| --- | --- | --- |
| Guest clock at restore | 6,082 s behind: the time since parking | Within 0.3 s of the host |
| Uptime and kernel timestamps | Exclude the parked time | Include the parked time (fork logged at 6,142 s) |
| No hook, after 60 s | Still 6,082 s behind: chrony's `makestep 1 3` doesn't step | 0.32 s off |
| With the hook, after 60 s | 0.021 s off | 0.021 to 0.025 s off |

The identity hook took 0.40 s (QEMU) and 0.31 s (Cloud Hypervisor) end to end.

## Clone versus cold boot

The same image was booted twice cold and cloned in both variants. The comparison covered packages, the runner's environment, units, mounts, kernel command line, modules, network, `/etc` hashes and `sysctl`. Differences between the two cold boots are noise and are subtracted.

| Area | Clone A against cold boot, beyond cold-boot noise |
| --- | --- |
| Packages (686), kernel command line, modules, `/etc` | None. The same 8 `/etc` files (hostname, machine-id, SSH host keys) differ between any two VMs |
| Mounts, network, runner environment | None: only per-boot values (a pipe inode, the docker0 MAC, systemd invocation IDs) |
| `sysctl` | None beyond `kernel.hostname` and `net.ipv4.tcp_fastopen_key`, which differ between any two boots. Between two clones of one template the TCP Fast Open key is **the same**, on both backends (checked directly: [shared kernel secrets](#shared-kernel-secrets)) |
| Units | `systemd-hostnamed` running (started by the hook's `hostnamectl`; it stops when idle). Cloud Hypervisor clones also had an `apt-daily-upgrade` run and `fwupd` starting: timers that came due during the 1.7 h the template was parked |
| Variant B only | `snapd` not yet running, and tmpfs and MemTotal sizes 4 KB smaller: left over from the template's own boot |

## A real job on a cloned runner

One `workflow_dispatch` per case on a private throwaway repository, `hotstage/vm-fork-spike`, with a job of five steps: set up, an identity echo, a `docker run` of an Alpine image, the uniqueness probe, and clean-up. Five dispatches in all; every runner registration was deleted afterwards.

| Runner | Run | Result | Listening after restore or create | Dispatch to job done |
| --- | --- | --- | --- | --- |
| QEMU clone, A | 49229393792 | success | 2.65 | 9.30 |
| Cloud Hypervisor clone, A | 49229436592 | success | 2.86 | 9.56 |
| QEMU clone, B | 49229480704 | success | 3.13 | 9.47 |
| Cloud Hypervisor clone, B | 49229528478 | success | 3.18 | 9.94 |
| QEMU cold boot | 49229592966 | success | 8.52 | 9.25 |

The repository is private and archived, so the run ids are given without links; its members can open them under its Actions tab. In every case the unmodified runner took its job, ran it in 5 to 6 s, removed its credentials as an ephemeral runner does, and exited with code 0. Dispatch to done is about 9.5 s in every case: GitHub's queueing and assignment take the same time whatever the VM.

## Shared kernel secrets

Two clones of one variant A template, restored together, without the hook: the TCP Fast Open server key (`net.ipv4.tcp_fastopen_key`) and `boot_id` were **identical** on both backends. The key can be replaced at runtime with `sysctl -w`, so the identity hook must set a new one. `boot_id` can't be replaced.

## Density

1, 2, 4 and 8 clones of a variant A template started at once. Memory is the proportional set size (PSS) of each VM process, summed, from `smaps_rollup`: shared pages are divided between the processes that map them. It includes the guest's RAM and the VMM's own memory. "Shared" is the template's file-backed pages that are mapped by more than one clone. "Private" is anonymous memory: pages a clone has written. The workload ran at 1 and 8 clones: a shallow `git clone` of actions/runner, a `docker build` of a Python image with pytest, 200 tests in a container, and a `tar | gzip` of the clone.

| Backend | Clones | Runner listening (fastest to slowest) | PSS idle | Per clone | Shared | Private | PSS after the workload | Per clone | Workload time |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| QEMU | 1 | 2.55 | 487 MiB | 487 MiB | 12 MiB | 161 MiB | 1,219 MiB | 1,219 MiB | 14.7 s |
| QEMU | 2 | 2.47 to 2.47 | 657 MiB | 328 MiB | 660 MiB | 323 MiB | | | |
| QEMU | 4 | 2.59 to 2.92 | 992 MiB | 248 MiB | 1,338 MiB | 652 MiB | | | |
| QEMU | 8 | 2.63 to 3.01 | 1,654 MiB | 206 MiB | 2,698 MiB | 1,305 MiB | 6,202 MiB | 775 MiB | 22.4 s |
| Cloud Hypervisor | 1 | 2.94 | 1,155 MiB | 1,155 MiB | 0 | 752 MiB | 2,248 MiB | 2,248 MiB | 17.2 s |
| Cloud Hypervisor | 2 | 2.97 to 3.09 | 1,941 MiB | 970 MiB | 768 MiB | 1,541 MiB | | | |
| Cloud Hypervisor | 4 | 3.39 to 3.56 | 3,550 MiB | 887 MiB | 1,583 MiB | 3,135 MiB | | | |
| Cloud Hypervisor | 8 | 3.91 to 5.55 | 6,883 MiB | 860 MiB | 3,047 MiB | 6,447 MiB | 12,216 MiB | 1,527 MiB | 27.0 s |

A cold-booted VM, for comparison, on a quiet host:

| Backend | PSS idle | PSS after the workload |
| --- | --- | --- |
| QEMU | 1,515 MiB | 2,005 MiB |
| Cloud Hypervisor | 1,378 MiB | 1,820 MiB |

What the numbers show:

- **QEMU clones share well.** An idle clone costs 206 MiB when 8 share a template, against 1,515 MiB for a booted VM. Sharing survives the workload: the shared pages grew from 2.7 to 3.9 GiB, because clones that read the same template pages keep sharing them. After the workload, each of 8 clones costs 775 MiB, against 2,005 MiB for one booted VM.
- **Cloud Hypervisor clones carry about 750 MiB of private memory each from the start,** against about 160 MiB for QEMU, although both share similar file-backed pages. So a lone Cloud Hypervisor clone saves little over a cold boot, and uses more after a job. Whether its restore copies part of guest memory or its process allocates more was not established. It is an open question for P2-03.
- **Start time holds up under concurrency.** Eight QEMU clones started together were all listening within 3.0 s.
- **The disk is barely touched.** The workload read 41 MiB and wrote 275 MiB on each clone's disk (QEMU block statistics). The template's page cache served the rest.
- **The host page cache doesn't grow with clones.** It stayed between 29.6 and 30.0 GiB for 1 to 8 QEMU clones.

## Disk

**At spike size** (4.36 GB allocated, 14,660 extents):

| Per-job disk | Create | Space |
| --- | --- | --- |
| btrfs reflink copy | 106 ms (245 ms with `sync`) | 0 until written (all extents shared) |
| qcow2 overlay on the raw image | 33 ms | 197 KB |

**Padded** to a realistic size: the base image grown to 96 GiB, with 52 GB of real files added under `/opt/pad` (copies of a host's `/usr` twice, `/opt` and Rust toolchains, about 815,000 files, counted in the source trees). That gives 59.5 GB allocated in 28,068 extents.

| Per-job disk | Create | Space |
| --- | --- | --- |
| btrfs reflink copy | 195 ms (343 ms with `sync`) | 0 until written |
| qcow2 overlay | 45 ms | 198 KB |

A reflink's time grows with the number of extents (about 7 µs each here), not with the data: 14 times the data cost less than twice the time. Both kinds of per-job disk cost no space until the job writes. Either is made before the restore starts, so neither is on the clone's critical path.

**Host page cache.** Two QEMU VMs booted from the padded image, starting from a cold host cache, and each read the same 4.25 GB tree (`/opt/pad/rustup`, through `tar | wc -c`) at the same time:

| Per-job disk | Host page cache growth | Read time |
| --- | --- | --- |
| Each VM on its own btrfs reflink copy | +5,278 MiB | 21.5 s |
| Each VM on a qcow2 overlay of one raw image | +3,250 MiB | 20.7 s |

With overlays, both VMs read one backing file, and the host cache grew by 3,250 MiB. That is less than the 4,054 MiB `tar` counted, which includes a 512-byte header and padding for every file, so it is consistent with one cached copy. Reflink copies are separate files as far as the page cache is concerned, and the cache grew 1.6 times as much. Why it was not a full second copy was not established. Each guest also cached the files in its own RAM: the two VMs' memory was 11.4 GB either way.

For clones, the difference is smaller than for cold boots, because a clone already shares the template's in-guest page cache through the memory file: a realistic job read only 41 MiB from its disk. It matters for jobs that read large parts of the image, such as an Android build reading the SDK.

## Extrapolation to a full runner image

A full runner image is 60 to 70 GB used, against 4.4 GB for the spike's. How each result should change:

| Measurement | Spike | Expected with a 60 to 70 GB image | Why |
| --- | --- | --- | --- |
| Clone to listening | 2.65 s | About the same | The clone maps memory and copies extent references. Neither depends on disk size: the padded image's reflink took 0.2 s against 0.1 s. Runner start-up is unchanged |
| Per-job disk copy | 0.1 to 0.2 s | 0.2 to 0.5 s | Grows with extent count, not size |
| Cold boot to listening | 8.7 s | Longer | A full image starts more services. This only affects the template build and `--cold` |
| Template memory | 1.5 GB used of 16 GiB | Larger | A full image's boot and warm-up touch more pages. Clones share them, so per-clone cost rises less |
| Idle clone memory (8 clones) | 206 MiB | Somewhat larger | Private pages come from the hook and the runner's start, which don't change. Shared pages are divided among clones |
| Clone after a job | 775 MiB | Depends on the job | It is the job's own working set. The image size doesn't matter |
| Boot reads from disk | 492 MiB (11%) | A smaller share | The extra 55 GB is tools a boot never touches, such as the Android SDK and tool cache |
| Download to the first template | n/a | About 10 min at 100 MB/s, once per image version | Assumed link speed, not measured |

None of these is measured with a real runner image. They are the hypotheses P1-07 tests.

## What P1-07 must re-measure

Once P1-07 has built a full runner image, repeat:

1. Cold boot to listening, and template build and park time, for each backend.
2. Clone to listening, 10 runs per backend, variant A only.
3. Template memory file size, and idle and after-job memory at 1, 2, 4 and 8 clones, with a workload from the conformance corpus.
4. How much of the image a cold boot and a template build read, to decide whether a lazy first template is worth building.
5. Per-job disk creation, page-cache sharing and write throughput, with reflinks and with qcow2 overlays.
6. The clone-versus-cold-boot comparison, including `dpkg -l` against GitHub's own package list.
7. The clock and identity probe, to confirm the hook still covers everything the full image starts.
