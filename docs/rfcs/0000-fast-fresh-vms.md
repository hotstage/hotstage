---
rfc: "0000"                  # Set to the pull request number when the RFC is decided.
title: "Fast fresh VMs: container start-up speed with VM fidelity"
authors:
  - "Thomas Bernier (@thomasbernier97)"
status: draft
created: 2026-12-14
discussion: https://github.com/hotstage/hotstage/pull/NNNN
discussion-started:
fcp-started:
decided:
tracking-issue:
supersedes:
superseded-by:
---

# RFC 0000: Fast fresh VMs: container start-up speed with VM fidelity

## Summary

Hotstage runs each job in its own VM. Today that would mean booting a whole operating system for every job. This RFC proposes forking each job's VM from a parked template instead:

1. Hotstage boots the image once per image version and machine.
2. It parks that VM before any runner identity exists.
3. It gives each job a copy-on-write clone of the template's memory and disk.
4. A host-driven hook makes each clone unique, and the job's just-in-time runner config is injected after restore.

The runner stays GitHub's official, unmodified runner, and every job still gets its own VM that no other job has used. The RFC redefines "fresh VM" to mean "pristine, and never used by another job" instead of "freshly booted". Every observable difference from a booted VM becomes an item in the fidelity report.

On the Linux test host, a clone's unmodified runner is listening for a job 2.65 s after the restore request (median of 10), against 8.70 s for a cold boot. About 0.5 s of that is the clone itself; the rest is the runner starting and opening its session with GitHub. act, which reuses a container image on disk, starts a trivial job's first step in 0.78 s. Eight concurrent QEMU clones of a 16 GiB guest use 206 MiB of host memory each when idle and 775 MiB after a realistic job, against 1.5 and 2.0 GiB for one booted VM. Cloned runners ran real GitHub Actions jobs successfully.

## Motivation

[act](https://github.com/nektos/act) is fast because a container starts in well under a second from an image already on disk. The same choice causes most of its fidelity complaints: a different kernel, a different filesystem layout, no systemd and Docker-in-Docker problems.

Hotstage's [charter](../../CHARTER.md#design-principles) chose the other side: GitHub's official runner, unmodified, in one fresh VM per job. Done naively, that costs a full OS boot and cold caches on every job. On the spike's host, a cold boot takes 8.7 s before the runner is listening for a job, with the small spike image; a full runner image boots more services.

The working hypothesis tested here: VMs are not slow because they are VMs. They are slow because each one boots a whole OS and starts with empty caches. Remove those two costs and most of the gap to act goes away. The spike [confirms it](#evidence-from-the-spike) on Linux.

**Use cases:**

- Running a workflow locally many times while editing it, where a 15 s boot before every job dominates.
- Running many jobs of a matrix at once on one machine, where each booted VM costs its full memory.
- Re-running a failed job, and later re-running it from just before the failing step ([step checkpoints](#step-checkpoints)).

**Out of scope:**

- Building the VM manager, control plane, warm pool or image store (P3-17 to P3-24).
- The full runner-images image (P1-07).
- macOS and Windows prototypes (P1-05, P1-06, P1-08, P1-09).
- Choosing the backend (P2-03): this RFC recommends, and P2-03 decides.

## Detailed design

### Goals in numbers

Targets for the time from `hotstage run` to the job's first step running, on a Linux host like the [test host](0000-fast-fresh-vms/measurements.md#test-host):

| Case | What it includes | Target | Measured today (spike) | act on the same host |
| --- | --- | --- | --- | --- |
| Warm: template exists for the image version | restore, identity hook, runner start, job assignment | 4 s | about 3.7 s: 2.65 to listening, then 1 s of the runner's job set-up (assignment by GitHub took 4 s more, which Hotstage's own control plane replaces) | 0.78 (trivial), 1.30 (realistic) |
| Pre-warmed: clone restored and runner started when the workflow was saved | job assignment and set-up only | 1.5 s | not measured (**hypothesis**: about 1 s of set-up plus local assignment) | n/a |
| Cold: no template yet for this image version, image on disk | boot, warm-up, park, then warm | 15 s with the spike image; P1-07 sets it for the full image | about 13 s: cold boot to ready 8.7 s, warm-up and park under 1 s (QEMU), then the warm path | 22.7 (trivial) and 38.2 (realistic), image pull included |
| Full-fidelity `--cold` | boot per job | no target: the boot is the point | 8.70 to listening, plus set-up | n/a |

Density target, with QEMU-style file-backed templates: 8 concurrent jobs of a 16 GiB guest on a 64 GB host with at least half the host's memory left for the jobs' own growth, and up to 32 idle pre-warmed clones in under 8 GB. Measured: 8 clones used 6.2 GiB after a realistic job; one idle clone costs 206 MiB when 8 share a template (32 is an extrapolation).

### What "fresh" means

The charter's second principle says each job gets "one fresh VM". This RFC proposes this definition, for the glossary (`docs/glossary.md` on `main`):

> **Fresh VM:** a VM that is pristine and that no other job has used. Its memory and disk come from an image or a template that no job has run in, and it is destroyed after its one job. A fresh VM may be freshly booted, or cloned from a parked template.

Why the principle still holds:

- **Isolation is unchanged.** Each job still has its own kernel, memory, disk and network, and nothing a job does can reach another job's VM. A clone's copy-on-write memory and disk are private from the first write.
- **Pristine is unchanged.** A template is parked before any job identity exists, and no job ever runs in it. Clones are used once.
- **The runner is unchanged.** It starts in each clone with its own JIT config, exactly as in a booted VM.
- **What changes is history.** The VM's past starts before the job: its uptime, its boot record and some identifiers. Every such difference is listed in the [fidelity analysis](0000-fast-fresh-vms/fidelity.md) and appears in the fidelity report.

Full-fidelity mode keeps a way to boot per job (`--cold`) for jobs where the boot itself matters.

### Architecture

```text
 image store ──► local image (raw, read-only)
                    │  boot once per image version per machine
                    ▼
            template builder ── first-use installs (P3-36), warm-up, park
                    │  memory file + device state + disk (all read-only)
                    ▼
               clone pool ── pre-warm on save ── restore on run
                    │  copy-on-write memory, reflink or overlay disk
                    ▼
   per-job VM ── identity hook (host-driven) ── JIT config ── runner ── job
```

#### Template builder

For each image version and machine, Hotstage boots the image once and waits until:

- cloud-init and systemd have finished;
- Docker is active;
- the first-use installs the user has accepted (P3-36) are done.

It then warms the guest's page cache with what a job start touches first: the runner's binaries (`Runner.Listener --version`) and `docker info`. Finally it parks the VM: it pauses the VM and writes the memory and device state.

- **QEMU:** the template's RAM is a file (`memory-backend-file,share=on`). Parking uses the `x-ignore-shared` migration capability, so only 644 KB of device state is written, in 0.09 s. The memory file is sparse: 1.5 GB of its 16 GiB was used.
- **Cloud Hypervisor:** a normal snapshot writes all of guest RAM (16 GiB, in 4 to 12 s).

The template is parked **before the runner is configured** (variant A). The spike also measured parking with the runner already listening (variant B). B gains nothing and breaks identity, as [Evidence](#evidence-from-the-spike) shows, so the design rejects it.

A template is version-stamped with the image version, the backend and its version, the guest kernel and the CPU model. If anything differs, Hotstage rebuilds the template.

#### Clone pool and pre-warming

A clone is cheap to make, so the pool holds few clones or none.

- **On run:** Hotstage restores a clone on demand: 0.10 s to a running guest whose agent answers (QEMU; 0.17 s with Cloud Hypervisor).
- **On save:** Hotstage reads the workflow when the file is saved. It can restore and pre-identify one clone per job before the user presses run, and pull the service containers' images through the host cache. A pre-warmed clone costs memory only for the pages it has touched: 206 MiB idle, when 8 share a QEMU template.
- **Pool size:** bounded by host memory. A pre-warmed clone that isn't used within a set time is destroyed, never reused for another workflow.

#### Per-job identity and uniqueness hooks

Identity is injected by the host after restore, never baked into a template. Linux gives user space no notification of a VM fork (the vmgenid uevent was reverted, see [prior art](0000-fast-fresh-vms/prior-art.md#uniqueness-after-restore)), so the host drives the hook.

The host sends the hook over a device channel that survives restore: a virtio console in the spike, vsock in the real design. A network connection would not survive restore. The hook runs in this order, before the runner starts. Each step's cost was measured ([uniqueness](0000-fast-fresh-vms/measurements.md#uniqueness)).

1. **Clock:** step to the host's time, then `chronyc makestep`. It must come first: the runner signs its JWTs with this clock.
2. **RNG:** mix in host randomness, then reseed the CRNG (`RNDRESEEDCRNG`). The VM generation ID device already reseeds on restore; this closes the window before it.
3. **Kernel secrets:** set a new TCP Fast Open server key (`net.ipv4.tcp_fastopen_key`), which every clone otherwise shares (measured). The spike's hook did not yet do this.
4. **Machine ID:** write a new `/etc/machine-id`.
5. **Hostname.**
6. **SSH host keys:** regenerate them, then restart sshd.
7. **Network:** renew the DHCP lease and flush the neighbour cache.
8. **JIT config:** write it to the runner's folder and start the runner.

The spike's hook took 0.31 to 0.40 s; 0.27 s of it is SSH key generation, which could be done ahead for pre-warmed clones.

The spike found a trap in step 7. A clone must see the same gateway MAC address as its template saw, or its ARP entry is stale and its first connections stall: the spike saw a 10 s first DNS lookup. Hotstage must give every VM's network a fixed gateway MAC, and flush the neighbour cache as a safety net.

#### Disk and image layout

- **Image:** stored once per version as a raw file, read-only, on a filesystem with reflinks (btrfs, XFS or APFS) where possible.
- **Template disk:** a reflink copy of the image, written during the template build, then read-only.
- **Job disk:** a qcow2 overlay on the template's read-only raw disk. The spike compared it with btrfs reflink copies ([disk](0000-fast-fresh-vms/measurements.md#disk)). With a 59.5 GB image, an overlay took 45 ms to create against 195 ms for a reflink, and neither took space until written. Concurrent jobs on overlays shared the host's page cache for the image; with reflink copies the cache grew 1.6 times as much. Overlays also work on any filesystem. Write throughput through qcow2 against raw was not measured; P1-07 should measure it with the full image before the choice is final. Reflink copies remain the fallback where the qcow2 layer costs too much.
- **The guest always sees a virtio block device with ext4,** as on GitHub. virtiofs as the root filesystem is rejected: Rust virtiofsd answers POSIX locks with ENOSYS, and DAX is experimental (see [prior art](0000-fast-fresh-vms/prior-art.md#lazy-and-shared-images)).

#### The image store: chunk granularity

R08 plans to ship images as chunked OCI layers of 256 to 512 MiB. The question was whether lazy loading at job start needs a finer granularity.

**It doesn't, because jobs never start from the image.** They start from a template, and a template is built from a local image. The image is on the critical path only for the first template of a new image version. The spike measured how much of the disk a boot reads: 492 MiB of a 4.36 GB image (11%). A realistic job on a clone read only 41 MiB from its disk, because the template's page cache served the rest.

The proposal: one granularity for the image store, and no lazy loading in version 1.

- Keep R08's large chunks for transfer and deduplication, compressed per chunk.
- Fetch the whole image before building its template. At an assumed 100 MB/s (not measured), a 60 GB image takes about 10 minutes. That happens once per image version, in the background, while the previous template keeps serving jobs.
- To serve a first job before the download ends, add a seekable index inside each chunk later, as eStargz and SOCI do at 4 MiB. A boot read 11% of the spike image, and probably a smaller share of a full image whose extra tools a boot never touches, so that could cut the time to the first template from the full download to the part a boot reads (**hypothesis** until P1-07 measures it). It is not needed for warm starts and is left as a [future possibility](#future-possibilities).
- Content-defined chunking is not needed for deduplication across versions if the filesystem build is deterministic, as R08 plans: fixed chunks of a deterministic ext4 then line up. Lambda's 512 KiB fixed chunks over a deterministic ext4 show this works at scale, with a mean of 4.3% unique chunks per upload.

One correction to R08: Tart's layers are LZ4-compressed, not zstd.

#### Where first-use installs happen

Components that can't be published, such as the Android SDK and Chrome (P3-36), are installed once the user accepts their licences. With templates, they are installed **in the template build, once per image version per machine**, and every clone inherits them. A job never pays for them. A user who accepts a new licence triggers a template rebuild, in the background.

#### Host caches

Guests still make real pulls and real cache calls; the control plane serves them from host-side caches:

- a Docker registry pull-through cache;
- action tarballs;
- the Actions cache service.

A registry mirror in the guest's `daemon.json` is a guest configuration change, so it is reported (`cache.registry-mirror`). Serving the registry through the guest's normal DNS name and a host-trusted proxy needs no guest change, but is harder. The choice is left to P3-24.

#### Step checkpoints

Most speculative. Snapshot a job's VM between steps, so that a re-run can restore just before the failing step and the user can open a shell in that exact state.

The runner holds the whole job plan in memory, so a checkpoint is valid only if the job's definition is unchanged. Rule: a checkpoint is keyed by a hash of the job's resolved definition: the workflow file, the inputs, and the action references resolved to commits. It is used only on an exact match.

The fidelity report says "resumed from a checkpoint after step N; steps 1 to N ran on (date)". The JIT config and tokens in a checkpoint are those of the original run, so a resumed job can't talk to GitHub in hybrid mode; it is local only. Its cost is one memory write per checkpoint (644 KB of device state plus the RAM dirtied since the template, with QEMU's file-backed memory). This RFC proposes the rule but no implementation.

#### Mapping to the backend interface

Each part above maps to a few backend operations. R04 isn't in the repository, so these names are this RFC's proposal for P2-03 to reconcile with R04's interface:

| Operation | QEMU | Cloud Hypervisor | Firecracker |
| --- | --- | --- | --- |
| `park(vm, dir)` | stop, `migrate file:` with `x-ignore-shared` | `vm.pause`, `vm.snapshot` | pause, snapshot create |
| `clone(template, disk)` | memory file `share=off,readonly=on,rom=off`, `-incoming` | `--restore memory_restore_mode=copyonwrite` with a per-clone `config.json` | load snapshot, File backend (MAP_PRIVATE) |
| `notify_fork` | new `vmgenid` GUID per clone | VM generation ID changes on every restore | VMGenID (Linux 5.18 and later) |
| `channel` (hook, JIT config) | virtio console or vsock | virtio console or vsock | vsock |
| `network` | user-mode or TAP per VM | TAP per VM in its own namespace | TAP per VM in its own namespace |

#### Modes

- **Fast:** the slim image and clones.
- **Full fidelity:** the full image and clones by default. `--cold` boots per job.
- **Hybrid:** unchanged; a clone runs the job that GitHub dispatched.

### macOS and Windows

The same rule applies on every platform: park before any identity exists, and mint identity in each clone. What differs is where identity lives and what each platform supports. The full design is in [platforms.md](0000-fast-fresh-vms/platforms.md). In short:

- **macOS:** the default is an APFS clone of a parked golden guest plus a cold boot, about 22 to 30 s on an M4 by third-party reports. Saved-state restore is an optional extra. Its constraints (matching configuration, one identifier per running guest, an unlocked host keychain, per-host encrypted files, and reported extra memory after restore) must be measured by P1-08 first. The licence's two-guest limit caps pre-warming at two guests per Mac.
- **Windows:** Microsoft now requires SID uniqueness through Sysprep for duplicated installs (KB5070568), so a memory fork of a booted Windows guest is unsupported. This RFC proposes forking **before** the SID exists: park a generalised guest at the start of its specialize pass, and let each clone mint its own SID. A pool of single-use members minted from that template, stored as copy-on-write deltas, moves the rest of specialize off the critical path. Both are hypotheses for P1-09.

### Evidence from the spike

The full results are in [measurements.md](0000-fast-fresh-vms/measurements.md). In seconds, median / p95 over 10 runs, on a quiet host:

| Path | Runner listening | First step (estimated) |
| --- | --- | --- |
| act, warm (trivial job) | n/a | 0.78 / 0.86 |
| act, warm, no pull check | n/a | 0.41 / 0.43 |
| act, cold (image pull) | n/a | 22.69 / 23.21 |
| QEMU cold boot | 8.70 / 8.87 | about 9.7 |
| Cloud Hypervisor cold boot | 8.83 / 12.59 | about 9.8 |
| QEMU clone, variant A | **2.65 / 2.96** | about 3.7 |
| Cloud Hypervisor clone, variant A | **2.82 / 3.11** | about 3.8 |
| QEMU clone, variant B | 3.02 / 3.09 | about 4.0 |
| Cloud Hypervisor clone, variant B | 3.20 / 3.39 | about 4.2 |

"First step" adds the 1 s the runner took to set up a job once it was assigned. It leaves out the 4 s GitHub took to assign the job after the dispatch, which Hotstage's local control plane will replace with its own, shorter step.

**Confirmed:**

- **The working hypothesis.** Taking the OS boot and cold caches away cuts the time to a listening runner from 8.7 s to 2.65 s. Of the 2.65 s, the clone itself takes about 0.5 s (restore 0.06 s, agent 0.04 s, identity hook 0.36 s). The other 2.2 s is the unmodified runner starting and creating its session with GitHub, which costs the same after a cold boot. The remaining gap to act is the runner's own start-up, not the VM.
- **A cloned, unmodified runner works.** Clones from both backends and both variants, and a cold boot, each ran a real `workflow_dispatch` job to success, five dispatches in all.
- **Park before identity (variant A).** On both backends, variant B is 0.35 to 0.4 s slower, because it must stop the parked runner. Keeping that runner instead gives two clones one identity: one recovered its session, the other looped on "A session for this runner already exists" or exited.
- **Memory sharing, and that it survives a job.** With QEMU's file-backed template, an idle clone costs 206 MiB when 8 share a template, and 775 MiB after a realistic job, against 1.5 and 2.0 GiB for a booted VM. The template pages that clones share grew during the job, from 2.7 to 3.9 GiB.
- **VMGenID reseeds the kernel RNG.** Every clone logged "crng reseeded due to virtual machine fork" at restore, and RNG output differed between clones without any hook.
- **Clone equals cold boot,** apart from history. Packages, kernel command line, modules, mounts, network and `/etc` matched a cold boot beyond the noise between two cold boots.
- **No lazy loading needed on the job path.** A clone's job read 41 MiB from disk.

**Rejected:**

- **Variant B** (see above).
- **Trusting chrony to fix the clock.** Its `makestep 1 3` never stepped a QEMU clone that was 1.7 h behind. The host must step the clock.
- **Cloud Hypervisor's copy-on-write restore as the density answer.** Each of its clones carries about 750 MiB of private memory from the start, so 8 idle clones used 6.9 GiB against QEMU's 1.7 GiB.

**New findings:**

- **The clock differs by backend.** A QEMU clone resumes at its parking time, and its uptime leaves the parked time out. A Cloud Hypervisor clone resumes within 0.3 s of real time, and its uptime includes the parked time.
- **Kernel secrets are shared.** Every clone of a template has the same TCP Fast Open server key, and the hook must replace it.
- **Gateway MAC must stay fixed.** A clone whose gateway MAC changes waits about 10 s on its first DNS lookup.

#### Recommendation for P2-03

QEMU's file-backed templating, as documented for VM templating and used by Kata Containers, gave the best result on every measure here:

- the fastest restore (0.06 s);
- the cheapest parking (0.09 s, 644 KB written);
- a sparse memory file (1.5 GB used);
- four times better idle density than Cloud Hypervisor.

Cloud Hypervisor was close on start time. Its clock handling after restore is better, but it lost on memory and on parking cost: it writes 16 GiB per template.

This RFC therefore recommends that P2-03 weigh templating heavily, and test QEMU (or any backend that maps a shared memory file privately) against Cloud Hypervisor once the cause of its extra private memory is known. Firecracker's default restore is also a private mapping, and it remains a speed reference. Its lack of virtiofs and nested KVM is a separate question for P2-03.

### What is new here, and what is still a hypothesis

Most of the pieces exist. QEMU's templating, Cloud Hypervisor's copy-on-write restore, VMGenID and AWS's pattern of injecting a GitHub runner's JIT config after restore are all documented. What this RFC adds, as far as the sources gathered show:

1. **A precise rule for where to park.** Park before identity exists, mint identity per clone. Measured on Linux (variant A against B), and carried to Windows, where it becomes "fork before the SID".
2. **A redefinition of "fresh"** that keeps one-VM-per-job isolation and makes every difference from a booted VM a named, reported item, backed by a clone-versus-cold-boot comparison.
3. **No lazy loading on the job path.** Jobs start from local templates, so image chunking is a distribution question only, and R08's large chunks stand.
4. **Windows: fork before the SID, and a pool of single-use members stored as copy-on-write deltas** of one template (**hypothesis**, P1-09).
5. **Step checkpoints keyed by the hash of the resolved job definition,** disclosed in the fidelity report (**hypothesis**, no prototype).

Still hypotheses, not measured here:

- density and start times with a 60 to 70 GB image ([extrapolation](0000-fast-fresh-vms/measurements.md#extrapolation-to-a-full-runner-image));
- everything on macOS and Windows;
- pre-warming on save (the restore it relies on is measured, the editor integration is not);
- the trust-domain mitigation's sufficiency against page-sharing side channels.

## Effect on parity and the fidelity report

A clone runs the same image, kernel and runner as a cold boot, so it does not change the parity rate by design. The [clone-versus-cold-boot comparison](0000-fast-fresh-vms/measurements.md#clone-versus-cold-boot) is the evidence. What changes is the VM's history: uptime, boot record, `boot_id`, and the time and identity of processes started before parking. [fidelity.md](0000-fast-fresh-vms/fidelity.md) lists every difference with its hook or `clone.*` report item. The conformance suite should run each corpus entry both cloned and with `--cold` for one cycle, to measure that the two give the same results.

## Security and privacy considerations

**No secrets or identity in a template.** A template is parked before any runner is configured (variant A). It holds no JIT config, RSA key, token, repository content or user secret. Hotstage checks this before parking: the runner's folder must hold no `.runner` or `.credentials*` file, and the host's own copies of per-job secrets never enter the template build. The template's SSH host keys and machine ID are replaced in every clone. Variant B is rejected partly because its template holds a live runner registration and RSA key.

**Templates are read-only.** The memory file, device state and disk of a template are mode 0444 once parked. Clones map memory privately (QEMU `share=off,readonly=on`; Cloud Hypervisor `copyonwrite`) and write to their own disk copy. A clone can't change the template or another clone. A template is never resumed itself. Templates live in the user's own data folder, never in a shared or world-readable location.

**Page sharing and side channels.** Clones share the template's unmodified memory pages through the host page cache. That is the source of the density gain, and it creates a side channel: a process in one clone may infer, by timing writes (copy-on-write faults) or cache access, which shared pages another clone has touched. This is the same class of attack as KSM deduplication (CVE-2015-2877), and Kata Containers documents it for its VM templating: "If you care about such attack vector, do not use VM templating or KSM."

- **What is shared** is only the template's state from before any job: kernel, systemd, Docker, runner binaries. No job data is ever in a shared page. A clone's own writes go to private pages.
- **What one clone could learn** about another is which parts of the template's memory it has used since restore. That says little about a job's secrets, but it is not nothing: for example, which code paths ran.
- **Mitigation:** jobs from different trust domains (a user's private repositories and a pull request from a fork) don't share a template's memory. Hotstage keeps a template per trust domain, or cold boots per job for untrusted code. Full-fidelity mode with `--cold` shares nothing. KSM stays off.

**Shared memory layout.** Every clone has the template's kernel address layout (KASLR) and the same addresses for every process that ran before parking. An exploit that needs a leaked address learns it once for all clones from one template. Templates are rebuilt on every image update and can be rebuilt on a schedule, so a layout's lifetime is bounded. Reported as `clone.memory-layout-shared`.

**Shared random state in user space.** Processes started before parking (Docker, systemd, chrony) hold the same user-space RNG state in every clone. The kernel's RNG is reseeded on restore and by the hook, but those processes are not. Their random values, such as Docker's network names or a daemon's TLS session tickets, may repeat across clones. None of them hold job secrets. P3-18 decides whether to restart Docker in each clone; the spike did not measure its cost. The kernel's TCP Fast Open server key is also shared by every clone of a template (measured); unlike the others it can be replaced at runtime, so the identity hook must set a new one.

**Host-driven hooks.** The hook channel is a virtio console or vsock that only the host can open. It runs as root in the guest. It is installed in the image, not by the job, and it accepts commands only from the host side. After the runner starts, Hotstage stops sending commands except to collect results and tear down.

**Network.** Each clone has its own isolated network. Clones come back with the template's MAC and IP addresses, so they must never share a network segment. The host NATs each clone separately.

**Secrets in logs.** The spike leaked one JIT config into a log through an error message. Hotstage's hook channel must treat every payload as secret and never echo it in errors.

**Step checkpoints** hold a job's memory, which may include secrets and tokens. They are stored like the job's other data, removed with it, and never shared.

## Compatibility and migration

Nothing is built yet, so nothing migrates. The RFC changes the plan. The project's tracker is not in the repository, so the units below are those the P1-14 brief named, and each change is stated in terms of what this RFC asks of the unit. Thomas maps them to the tracker.

| Unit | Change this RFC proposes |
| --- | --- |
| P1-04 | The Linux VM prototype adds template park and clone, the identity hook and the fixed gateway MAC address, for whichever backend it builds. |
| P1-05, P1-06 | The macOS and Windows backend prototypes use the platform rules in [platforms.md](0000-fast-fresh-vms/platforms.md): APFS clone and cold boot on macOS; fork-before-SID on Windows. |
| P1-07 | Building the full runner image: repeat the [measurements that depend on image size](0000-fast-fresh-vms/measurements.md#what-p1-07-must-re-measure) on it. |
| P1-08, P1-09 | Add the macOS and Windows tests listed in [platforms.md](0000-fast-fresh-vms/platforms.md). |
| P2-03 | Backend choice: add park, clone and `notify_fork` to the criteria, with this RFC's measurements and its [recommendation](#recommendation-for-p2-03). |
| P2-04, P2-12 | The backend interface and the guest agent channel gain `park`, `clone`, `notify_fork` and a hook channel that survives restore. |
| P3-17 to P3-22 | The VM manager gains the template builder, version-stamped templates, the clone pool and pre-warming on save. Template rebuilds run in the background when the image, backend, kernel or accepted licences change. |
| P3-24 | Host caches: the registry pull-through cache, action tarballs and the Actions cache, with the `cache.registry-mirror` report item if the guest's `daemon.json` is changed. |
| P3-36 | First-use installs happen in the template build, once per image version per machine. |
| P9-03, P9-04 | The fidelity report gains the `clone.*` items in [fidelity.md](0000-fast-fresh-vms/fidelity.md), and the glossary the new definition of "fresh VM". |

## Drawbacks

- **More moving parts.** A template builder, version stamps, a clone pool and a hook are more code than "boot a VM". Each is a place for subtle bugs, such as a template from a stale image or a hook that silently fails.
- **The VM's past is visible.** Uptime, boot records and `boot_id` show the VM existed before the job. Most jobs don't care, but some tests check uptime or read the boot log. The report discloses it, and `--cold` exists for those jobs.
- **First run is slower.** The first job on a new image version pays for a cold boot plus parking the template.
- **Disk use.** Each template keeps its memory file on disk (1.5 GB used of a sparse 16 GiB file for the spike's guest with QEMU; Cloud Hypervisor writes all 16 GiB).
- **The side channel** described under [security](#security-and-privacy-considerations) needs templates per trust domain.

## Alternatives considered

- **Boot per job, faster.** A minimal kernel and init (Firecracker reaches `/sbin/init` in 125 ms) can boot quickly, but a runner image boots systemd, Docker and cloud-init. Cold boot measured 8.7 s to listening, 5.4 s of it before the guest agent answered. Optimising the boot can't approach a clone without changing the image, which costs fidelity.
- **A warm pool of booted VMs.** Keeping VMs booted and idle costs their full memory each and still needs identity injection. Clones are cheaper and give the same start time.
- **Parking with the runner running (variant B).** Measured. It gains nothing: an unmodified runner can't take a new identity in-process, so it must be killed and restarted, which is slower than starting it fresh. Its template also holds a live registration. Rejected.
- **Containers inside one long-lived VM.** This is act's model on macOS and Windows, through Docker Desktop's Linux VM. It is fast but loses the per-job kernel, systemd and isolation. Rejected by the charter.
- **virtiofs as root filesystem with a shared page cache.** Shares memory well, but differs from ext4 on a block device in locking and other behaviour. Rejected on fidelity.
- **Firecracker.** Restores fastest and its default restore is already copy-on-write. But it has no virtiofs and no nested KVM, and its documented clone network model is the same as Cloud Hypervisor's. It stays a speed reference; see the [recommendation](#recommendation-for-p2-03).
- **Lazy loading at job start.** Unnecessary, since jobs start from local templates, not from the image. Kept as a [future possibility](#future-possibilities) for the first template only.

## Prior art

The sources are summarised in [prior-art.md](0000-fast-fresh-vms/prior-art.md).

## Unresolved questions

- **Is the redefinition of "fresh" acceptable?** Thomas decides. If not, the design still works as a faster cold boot (`--cold`) with shared caches, and the measurements show what that costs.
- **Docker in the template.** Should each clone restart Docker, to give it fresh random state and a new engine ID, at a cost the spike didn't measure? Or is the shared state an acceptable report item?
- **`boot_id`.** Bind-mount a new one over `/proc/sys/kernel/random/boot_id`, which hides the shared value from the job but not from processes that already read it, or report it as shared?
- **Trust domains.** How fine-grained must template separation be: per user, per repository, or per pull request author?
- **Clock source.** Is a one-shot step by the hook enough, or should guests use `ptp_kvm` as a chrony reference clock to stay in step with the host for the whole job?
- **Windows support status.** Does Microsoft consider a VM copied during specialize a supported duplication? Possibly a question for Microsoft.
- **macOS licence.** Does a saved or suspended macOS guest count against the two-instance limit? A question for counsel.

## Future possibilities

- **Lazy first template.** A seekable index inside each image chunk (as eStargz and SOCI do) would let the first template of a new image version boot before the download ends. A boot read 11% of the spike image.
- **Working-set prefetch.** REAP-style recording of the pages a clone touches in its first seconds, prefetched at restore, would cut copy-on-write faults further.
- **Template sharing across machines.** Linux memory files could be shipped between identical hosts, though CPU model and kernel must match exactly. macOS can't: its saved state is encrypted per host.
- **Step checkpoints** as designed above, once the runner's in-memory plan is understood well enough to resume safely.
- **Remote clones.** SnowFlock showed VMs forked to other hosts with memory fetched lazily. The same templates could feed a remote pool.

## Decision

Not yet decided.
