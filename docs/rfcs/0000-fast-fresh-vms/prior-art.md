# Prior art: fast fresh VMs

Supporting material for [RFC 0000: Fast fresh VMs](../0000-fast-fresh-vms.md). Every source below was read on 13 December 2026. Dates in brackets are the source's own: a publication date, a page's "updated" date, or for a file in a repository, its last commit. "n/d" means the source shows no date. Claims marked **hypothesis** are not backed by a primary source.

## Contents

- [VM snapshot and fork systems](#vm-snapshot-and-fork-systems)
- [Uniqueness after restore](#uniqueness-after-restore)
- [Clocks after restore](#clocks-after-restore)
- [Lazy and shared images](#lazy-and-shared-images)
- [The runner around process start and restart](#the-runner-around-process-start-and-restart)
- [act](#act)
- [macOS and Windows](#macos-and-windows)

## VM snapshot and fork systems

**Firecracker.** Its default restore is already copy-on-write and shareable. In the docs' words, "Firecracker creates a MAP_PRIVATE mapping of the memory file", writes go "to a copy-on-write anonymous memory mapping", and "The design allows sharing of memory pages and read only disks between multiple microVMs" ([snapshot-support.md](https://github.com/firecracker-microvm/firecracker/blob/main/docs/snapshotting/snapshot-support.md), [2026-12-04]).

- **Other memory backends:** a userfaultfd handler (Uffd) is the alternative for lazy or remote memory ([handling-page-faults-on-snapshot-resume.md](https://github.com/firecracker-microvm/firecracker/blob/main/docs/snapshotting/handling-page-faults-on-snapshot-resume.md)).
- **No restore figure:** the docs say restore performance "depends on the memory size, vCPU count and emulated devices count".
- **Network state:** "not guaranteed that the state of the network connections survives".
- **Many clones of one snapshot:** the docs consider "resuming execution from the same state more than once insecure" without the steps in [random-for-clones.md](https://github.com/firecracker-microvm/firecracker/blob/main/docs/snapshotting/random-for-clones.md) [2026-02-24].
- **Network for clones:** each clone needs its own network namespace with NAT, because every clone comes back with the template's TAP name and IP address ([network-for-clones.md](https://github.com/firecracker-microvm/firecracker/blob/main/docs/snapshotting/network-for-clones.md), [2026-11-13]).

The often-quoted "few milliseconds" comes from Marc Brooker (AWS): "restore a MicroVM snapshot in as little as 4ms (or about 10ms for a full decent-sized Linux system)" ([blog post](https://brooker.co.za/blog/2022/11/29/snapstart.html), [2022-11-29]). Firecracker's own docs publish no restore figure. Its [SPECIFICATION.md](https://github.com/firecracker-microvm/firecracker/blob/main/SPECIFICATION.md) [2026-04-08] gives only boot figures: at most 125 ms to `/sbin/init`.

**zeroboot.** The project exists: [zerobootdev/zeroboot](https://github.com/zerobootdev/zeroboot), Apache-2.0, created 2026-03-15 ([Show HN](https://news.ycombinator.com/item?id=47412569), [2026-03-17]).

- **Mechanism:** Firecracker builds the template. zeroboot's own KVM code then creates each new VM, maps the memory file MAP_PRIVATE and loads the CPU state.
- **Claimed figures (self-reported):** p50 0.79 ms and p99 1.74 ms per spawn, about 265 KB per fork.
- **Limits:** one vCPU, no network, serial input and output only. The README calls it a "Working prototype".
- **Reading:** the sub-millisecond figure is real but describes a far smaller device model than a runner VM needs. It is not a full Firecracker restore.

**Snapshot-restore research.**

- **REAP** ([ASPLOS 2021](https://arxiv.org/abs/2101.09355)):
  - Page faults after restore are the real cost: functions run "95% higher" than when warm.
  - A restored footprint is 8 to 99 MB, against 148 to 256 MB for a fresh boot.
  - About 97% of pages are the same across invocations, so prefetching the recorded working set makes cold starts 3.7× faster on average.
  - The paper notes that production serverless platforms generally don't share memory between VMs.
- **FaaSnap** ([EuroSys 2022](https://www.sysnet.ucsd.edu/~voelker/pubs/faasnap-eurosys22.pdf)) is up to 3.5× faster than REAP.
- **Catalyzer** ([ASPLOS 2020 abstract](https://asplos.hosting2.acm.org/wp/wp-content/uploads/2020/abstracts/paper_5_0.html)) claims "<1ms latency in the best case" with `sfork`. Only the abstract was verified.
- **Potemkin** ([SOSP 2005](https://www.read.seas.harvard.edu/~kohler/class/aosref/vrable05scalability.pdf)) flash-cloned copy-on-write VMs from a reference image: 116 clones of a 128 MB image used 98 MB in total.
- **SnowFlock** ([EuroSys 2009](https://www.cs.toronto.edu/~brudno/snowflock_eurosys.pdf)) forked VMs to other hosts in 600 to 800 ms, fetching memory lazily; a child with a 1 GB footprint transferred only 40 MB.

**Systems that fork VMs for CI or sandboxes.**

- **AWS Lambda MicroVMs** is the closest match to this RFC: GitHub Actions runners on Firecracker snapshots, with the job's inputs injected after restore ([images and snapshots](https://docs.aws.amazon.com/lambda/latest/dg/microvms-images-snapshots.html), [GitHub workflows](https://docs.aws.amazon.com/lambda/latest/dg/microvms-integrations-github-workflows.html), n/d).
  - The image is a snapshot of the started application. A `/run` hook receives a per-VM payload after restore, and traffic waits until it returns.
  - AWS's sample, [GitHubRunnersOnMicroVMs](https://github.com/aws-samples/sample-lambda-durable-functions/tree/main/Industry%20Solutions/Software/GitHubRunnersOnMicroVMs) (MIT-0, [2026-10-05]), preinstalls the runner and POSTs its JIT config to the VM after restore. One fresh VM serves each job.
  - No restore time is published.
  - A community post ([AWS Builder Center](https://builder.aws.com/content/3Kzp58FKcEF0Wxy0Ow0s0OxV8VV/what-snapshot-restore-breaks-instance-identity-on-lambda-microvms), [2026-10-21]) reports five dispatches that got five VM IDs but one shared `boot_id`: "Snapshot-restore is not a boot."
- **E2B** ([e2b-dev/infra](https://github.com/e2b-dev/infra), Apache-2.0, [2026-12-13]): "A sandbox is a resumed snapshot."
  - Memory is served by userfaultfd from the template's memory file, and the disk is a copy-on-write NBD device.
  - Each sandbox gets its own network namespace. Environment variables and tokens are pushed in after restore.
  - Its [docs](https://docs.e2b.dev/sandbox/persistence) give about 1 s to resume.
- **CodeSandbox** ([How we clone a running VM in 2 seconds](https://dev.to/codesandboxio/how-we-clone-a-running-vm-in-2-seconds-39m3), [2022-09-02]): resuming from an mmap of the memory file takes about 200 to 300 ms, and clones use copy-on-write memory and disk files.
- **Actuated** cold-boots one Firecracker VM per build, in about 1 to 2 s ([docs](https://docs.actuated.com/), © 2023). No source says it uses snapshots.
- **AWS Lambda SnapStart** ([uniqueness](https://docs.aws.amazon.com/lambda/latest/dg/snapstart-uniqueness.html), n/d): "you must generate unique content after initialization". Lambda reseeds the kernel RNG on restore, but user-space generators such as Java's SHA1PRNG are not safe.
- **Kata Containers VM templating** ([doc](https://github.com/kata-containers/kata-containers/blob/main/docs/how-to/what-is-vm-templating-and-how-do-I-use-it.md), [2026-12-02]) uses the same QEMU pattern as this RFC's spike: a template with file-backed memory (`share=on`) and the `x-ignore-shared` migration capability, and clones that map the file privately and restore with deferred incoming migration.
  - 100 containers of 128 MB saved 9 GB, about 72%.
  - It warns of the KSM-style side channel CVE-2015-2877: "If you care about such attack vector, do not use VM templating or KSM."
- **QEMU** documents the pattern in [docs/system/vm-templating.rst](https://gitlab.com/qemu-project/qemu/-/blob/v11.1.4/docs/system/vm-templating.rst) (tag v11.1.4).
  - Clones use `readonly=on,rom=off`.
  - vhost-user devices are incompatible, because they need shared memory.
- **Cloud Hypervisor** v55.0 ([snapshot_restore.md](https://github.com/cloud-hypervisor/cloud-hypervisor/blob/v55.0/docs/snapshot_restore.md), release 2026-11-19) restores with `memory_restore_mode=copyonwrite`, which maps the snapshot's memory file privately.
  - It applies only to private guest memory, so it rules out vhost-user devices too.
  - Its on-demand mode needs userfaultfd privileges and fails when they are missing.
  - A VM generation ID device is always present and gets a new value on every restore ([PR #8907](https://github.com/cloud-hypervisor/cloud-hypervisor/pull/8907)).
- **crosvm** snapshots are "highly experimental ... 100% not supported" ([book](https://crosvm.dev/book/architecture/snapshotting.html)).

## Uniqueness after restore

**VMGenID.** Microsoft's [Virtual Machine Generation ID specification](https://download.microsoft.com/download/3/1/C/31CFC307-98CA-4CA5-914C-D9772691E214/VirtualMachineGenerationID.docx) [2012-08-01] defines a "128-bit, cryptographically random" identifier. Firmware exposes it through an ACPI device and announces a change with ACPI Notify 0x80. It changes when a snapshot is applied and when a VM is cloned, but not on pause and resume or live migration. The [UAPI group](https://uapi-group.org/specifications/specs/vmgenid/) restates it (v1.0, n/d).

- **QEMU:** `-device vmgenid,guid=…|auto`. The GUID is not part of the migration stream. On load, the destination writes its own GUID into the guest and sends the notification ([QEMU docs](https://www.qemu.org/docs/master/specs/vmgenid.html), n/d), so a distinct GUID per clone tells each guest it was forked.
- **Linux:** the `vmgenid` driver arrived in v5.18 (commit af6b54e2b5ba, Jason A. Donenfeld, 2022-03-13). On a change, `add_vmfork_randomness()` mixes the new ID into the RNG and reseeds the CRNG at once.
  - A uevent for user space (`NEW_VMGENID=1`) was added in v6.8, then reverted in v6.9-rc5 ([revert](https://lkml.rescloud.iu.edu/2404.2/03801.html), [objection](https://lkml.rescloud.iu.edu/2404.2/06714.html)).
  - Mainline today gives user space no notification of a fork, so the guest can't detect a clone by itself through udev. Hotstage's host must trigger the hook.
- **Ubuntu 26.04:** builds `CONFIG_VMGENID` as a module in the generic kernel ([annotations](https://git.launchpad.net/~ubuntu-kernel/ubuntu/+source/linux/+git/resolute/plain/debian.master/config/annotations?h=master-next)). Launchpad publishes no `linux-kvm` source for 26.04, so the `linux-kvm` flavour couldn't be checked.
- **Firecracker** still recommends RNDADDENTROPY and RNDRESEEDCRNG after resume to close the window before the reseed. It also recommends deleting systemd's random seed file before the snapshot and bind-mounting over `boot_id` ([random-for-clones.md](https://github.com/firecracker-microvm/firecracker/blob/main/docs/snapshotting/random-for-clones.md)).

**systemd and identity files.**

- **machine-id:** [machine-id(5)](https://www.freedesktop.org/software/systemd/man/latest/machine-id.html) (systemd 262) says "The ID of each machine should be unique" and that generic images ship the file missing or empty. No systemd release reacts to a VM fork or regenerates the machine ID while running. Ubuntu 26.04 ships systemd 259.
- **boot_id** is "generated the first time this is retrieved, and unvarying after that" ([kernel docs](https://docs.kernel.org/admin-guide/sysctl/kernel.html)). The file is mode 0444 and writes fail, so a clone keeps its template's `boot_id` unless something bind-mounts over it.
- **SSH host keys:** cloud-init's SSH module runs once per instance and deletes and regenerates them ([modules](https://docs.cloud-init.io/en/latest/reference/modules.html)). Ubuntu's openssh also regenerates them on first boot. Neither runs in a clone, which isn't a boot.
- **DHCP client identity:** systemd-networkd derives its DHCP client DUID from the machine ID. Netplan's `dhcp-identifier: mac` overrides that ([netplan](https://netplan.readthedocs.io/en/stable/netplan-yaml/)).

## Clocks after restore

- **kvmclock:** its wall clock is the boot-time wall clock ([KVM MSRs](https://docs.kernel.org/virt/kvm/x86/msr.html)). QEMU restores kvmclock without KVM's `KVM_CLOCK_REALTIME` flag (from QEMU's source), so a restored guest resumes at its snapshot time, behind by however long it was parked. Firecracker documents the same, with an opt-in `clock_realtime` that makes the clock "suddenly jump" instead.
- **Ubuntu's default time daemon** has been chrony since 25.10 ([announcement](https://lists.snapcraft.io/archives/ubuntu-release/2025-May/006423.html), [2025-05-22]; [Ubuntu Server docs](https://ubuntu.com/server/docs/how-to/networking/chrony-client/)). The 26.04 package ships `makestep 1 3`, which steps the clock only during the first three updates.
- **chrony with a large offset:** [chrony.conf](https://chrony-project.org/doc/4.6/chrony.conf.html) says it slews later offsets instead of stepping them. Its [FAQ](https://chrony-project.org/faq.html) suggests `makestep 1 -1` for VMs resumed with the wrong time.
- **systemd-timesyncd** always steps when the offset is 0.4 s or more (from its source).
- **ptp_kvm:** gives the guest the host's `CLOCK_REALTIME` through a hypercall, and chrony can use it as a reference clock (`refclock PHC /dev/ptp0`).
- **QEMU's guest agent** sets the time with `guest-set-time` ([qemu-ga reference](https://www.qemu.org/docs/master/interop/qemu-ga-ref.html)).

## Lazy and shared images

**Chunk sizes in use** (each from the project's source or paper):

| System | Unit of transfer or lazy fetch | Compression | Source |
| --- | --- | --- | --- |
| Tart OCI disk layers | 512 MiB layers; zero holes skipped at 4 MiB | LZ4 (not zstd) | [DiskV2.swift](https://github.com/cirruslabs/tart/commits/main/Sources/tart/OCI/Layerizer/DiskV2.swift) [2026-12-08] |
| AWS Lambda container images | 512 KiB fixed chunks over a deterministic ext4 | none; all-zero chunks skipped | [Brooker et al., ATC 2023](https://www.usenix.org/conference/atc23/presentation/brooker) |
| eStargz | 4 MiB | gzip or zstd per chunk | [estargz.go](https://github.com/containerd/stargz-snapshotter/blob/main/estargz/estargz.go) |
| SOCI | 4 MiB spans | gzip, independently decompressible spans | soci-snapshotter source |
| Nydus | 2 MiB (code) | zstd | Nydus source |
| casync / desync | content-defined, 16/64/256 KiB min/avg/max | zstd per chunk | casync and desync source |
| nbdkit cow filter | 64 KiB blocks | none | [nbdkit-cow-filter](https://libguestfs.org/nbdkit-cow-filter.1.html) |

Note for R08: Tart compresses with LZ4, not zstd, and uses 512 MiB layers. Its deduplication works per layer digest at the same offset only.

**How much of an image a start reads.**

- **Slacker** ([FAST 2016](https://www.usenix.org/conference/fast16/technical-sessions/presentation/harter)): "pulling packages accounts for 76% of container start time, but only 6.4% of that data is read". The median image read 20 MB of 329 MB uncompressed.
- **Lambda** ([ATC 2023](https://www.usenix.org/conference/atc23/presentation/brooker)):
  - About 80% of new uploads have no unique chunks at all; the mean upload is 4.3% unique.
  - Chunks come 67% from the worker's cache and 32% from an availability-zone cache.
  - An AZ cache hit takes a median 550 µs, against 36 ms from S3.

**Lazy block and file systems.**

- **EROFS over fscache:** its on-demand mode (v5.19) was deprecated in v6.12 and removed in v7.2 (commit c37460cd9b2f, 2026-06-22), with cachefiles' on-demand mode removed in v7.3. The replacements are EROFS file-backed mounts and fanotify pre-content hooks (`FAN_PRE_ACCESS`, v6.14).
- **ublk** (v6.0 and later) supports unprivileged devices ([docs](https://docs.kernel.org/block/ublk.html)).
- **QEMU's block layer** has a copy-on-read filter and `block-stream` for filling a local copy in the background.
- **desync** can mount a chunked index with FUSE "so a VM can boot from a disk image in a remote store".
- **FastCDC** ([ATC 2016](https://www.usenix.org/conference/atc16/technical-sessions/presentation/xia)) is about 10× faster than Rabin-based content-defined chunking. The paper cites "10-20% more redundancy" detected than with fixed-size chunks.
- **virtiofs DAX** is "experimental". Upstream QEMU has no DAX window, and Rust virtiofsd 1.15.0 answers DAX mapping requests and POSIX locks with ENOSYS ([virtio-fs](https://virtio-fs.gitlab.io/)). A root filesystem on virtiofs would therefore differ from ext4 in locking, among other things.

## The runner around process start and restart

From actions/runner at [v2.339.0](https://github.com/actions/runner/tree/v2.339.0) (tag commit 13844c3e, released 2026-12-10):

- `--jitconfig` is decoded and written to disk as `.runner`, `.credentials` and `.credentials_rsaparams` ([Runner.cs](https://github.com/actions/runner/blob/v2.339.0/src/Runner.Listener/Runner.cs)). The RSA key is read from disk again each time a JWT is signed. An ephemeral (JIT) runner deletes these files after its one job.
- **Start-up:** the runner creates a session, prints "Listening for Jobs" and long-polls with a client timeout of 60 s (v1 protocol) or 100 s (broker).
  - Nothing detects a dead connection sooner than that timeout; the first retry follows 15 to 30 s later.
  - "A session for this runner already exists" is retried every 30 s, giving up after about 4 minutes with exit code 5.
- **Clock sensitivity:** JWTs are signed with the VM's clock and are valid for 5 minutes. The server's clock-skew error makes the runner warn and retry for 30 minutes. Job lock renewal stops once the local clock passes the lock's expiry plus 5 minutes. So the guest clock must be right before the runner starts.
- **`ForceTokenRefresh`** reloads credentials and reconnects in the same process.
- **`RunnerRefreshConfig`** writes `.runner_migrated` or `.credentials_migrated` and restarts the session in the same process once no job is running. Neither message restarts the process.

## act

act v0.2.99 (2026-11-28) creates one long-lived container per job from the platform image, with entrypoint `tail -f /dev/null`. It runs every `run:` step and JavaScript action through `docker exec` in that container ([run_context.go](https://github.com/nektos/act/blob/v0.2.99/pkg/runner/run_context.go)). It pulls the image on every run by default (`--pull=true`) and caches actions as git clones under `~/.cache/act`.

Its [runners page](https://nektosact.com/usage/runners.html) (n/d) says the default images "do not contain all the tools", that "GitHub Actions are running in fully virtualized machines while act is using Docker containers", and that Docker "does not support running systemd". On macOS and Windows, Docker Desktop runs containers in a Linux VM ([Docker VMM docs](https://docs.docker.com/desktop/features/vmm/); [WSL 2](https://learn.microsoft.com/en-us/windows/wsl/compare-versions), [2026-06-02]), so there act already pays for one VM, shared by every job.

## macOS and Windows

**macOS.** Facts from Apple's documentation, the licence, and the Tart and UTM issue trackers:

- **Save and restore:** `saveMachineStateTo` and `restoreMachineStateFrom` exist from macOS 14. Restore fails if the file is "incompatible with the current configuration", and the VM comes back paused.
  - [WWDC23 session 10007](https://developer.apple.com/videos/play/wwdc2023/10007/) says the files are "hardware encrypted" and that no other Mac or user account can restore them.
  - Apple says "Two VMs running concurrently shouldn't use the same identifier" (VZMacMachineIdentifier), and its sample deletes the save file after a restore.
- **Licence:** the macOS 27 licence ([EA2005](https://www.apple.com/legal/sla/docs/macOSGoldenGate.pdf), [2026-07-11]), section 2B(iii), allows "up to two (2) additional copies or instances" per Mac. They are for development, testing, macOS Server or personal non-commercial use. The licence does not say whether a saved, not running, guest counts.
- **macOS 27 additions:** `VZMacGuestProvisioningOptions` sets up a user, auto-login and SSH on first boot (guest must run macOS 27). DiskImageKit overlays "enable copy-on-write snapshots" over a read-only base. [WWDC26 session 224](https://developer.apple.com/videos/play/wwdc2026/224/) covers both and says nothing about saving or restoring state.
- **Tart:** [PR #1401](https://github.com/openai/tart/pull/1401) (open, [2026-10-31]) keeps `--dir` devices in a stable order so suspended VMs restore. It was tested only with a Linux guest. Tart's [FAQ](https://github.com/openai/tart/blob/main/docs/faq.md) calls an unlocked login keychain "an undocumented requirement".
- **UTM** [#8211](https://github.com/utmapp/UTM/issues/8211) ([2026-11-19]) reports a restored 20 GB macOS guest at 25 to 28 GB of process footprint within 2 minutes, against 20.5 GB after a cold boot. That figure is mostly compressed or swapped memory, and resident memory was no higher in a reproduction.

Research R09, Hotstage project, 13 Dec 2026 (partial run) adds these, each a **hypothesis** until P1-08 measures it:

- an APFS clone of a parked golden guest plus a cold boot reaches a responsive guest in about 30 s on an M4. The closest primary figure found is 22 s from boot to a passing SSH check on an AWS mac-m4 host ([computingforgeeks](https://computingforgeeks.com/?p=195567), [2026-12-02]);
- restore needs the same machine identifier and device order. Apple only says "incompatible with the current configuration" fails;
- whether two concurrent restores of one saved state work is unknown, and Apple's guidance points against it;
- Depot's macOS runners can't host these tests: [Depot](https://depot.dev/docs/github-actions/runner-types) documents no nested virtualisation for macOS.

**Windows.**

- **SID uniqueness is now enforced in practice.** [KB5070568](https://support.microsoft.com/help/5070568) ([2025-10-21]) says: "SID uniqueness enabled by Sysprep is required for OS duplication on Windows 11, versions 24H2 and 25H2, and Windows Server 2025 after installing Windows updates on and after August 29, 2025."
  - It calls cloning without Sysprep "unsupported cloning or duplication".
  - What breaks is Kerberos and NTLM authentication between machines that share a SID: credential prompts, SMB and RDP failures, `SEC_E_NO_CREDENTIALS`, and lsasrv event 6167.
  - The fix it gives is to rebuild the machines.
- **Sysprep rules:**
  - "Moving or copying a Windows image to a different computer without running the `Sysprep /generalize` command is not supported". Generalize "resets the security ID (SID)" ([Sysprep command-line options](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/sysprep-command-line-options), [2026-06-03]).
  - `/mode:vm` generalises a VM for redeployment on a hypervisor with the same hardware profile.
  - Running Sysprep again on an already deployed image is not supported ([disk duplication](https://learn.microsoft.com/en-us/troubleshoot/windows-server/setup-upgrade-and-drivers/windows-installations-disk-duplication), [2026-09-16]).
  - No Microsoft page covers forking a guest that is already running.
- **VM generation ID on Windows:** the ID changes whenever a VM starts from a snapshot or is "imported, copied, or cloned".
  - Windows' CNG uses it so that applications "always receive high entropy … even in the event of a virtual machine snapshot" ([Microsoft white paper](https://download.microsoft.com/download/3/1/C/31CFC307-98CA-4CA5-914C-D9772691E214/VirtualMachineGenerationID.docx), [2012-08-01]).
  - Active Directory domain controllers use it to reset their invocation ID and discard their RID pool.
- **Time:** Hyper-V's time integration service "detects whenever it has come back from a saved state or snapshot, and corrects the time" ([Ben Armstrong, "Time synchronization in Hyper-V"](https://learn.microsoft.com/en-us/archive/blogs/virtual_pc_guy/time-synchronization-in-hyper-v), November 2010). Azure's [time sync page](https://learn.microsoft.com/en-us/azure/virtual-machines/windows/time-sync) ([2026-11-20]) says it corrects only forward.
- **Disks:** a differencing VHDX leaves its parent unmodified ([about VHD](https://learn.microsoft.com/en-us/windows/win32/vstor/about-vhd), [2025-03-12]). qcow2 backing files are "never modified" unless committed.
- **Sizing:**
  - Hosted Windows runners have 4 vCPU and 16 GB for public repositories, 2 vCPU and 8 GB for private ones ([GitHub docs](https://docs.github.com/en/actions/reference/runners/github-hosted-runners), n/d).
  - runner-images builds Windows Server 2025 on a 150 GB disk (`os_disk_size_gb = 150` in `locals.windows.pkr.hcl`, actions/runner-images commit c0ba054).

Research R10, Hotstage project, 13 Dec 2026, recommends a pool of pre-specialised single-use clones from a generalised base: each booted once, parked, used once, with a unique MAC and VM generation ID and a time resync after restore. It compares three options:

- specialise per job, estimated at 1 to 3 minutes (**hypothesis**);
- that pool;
- one shared saved state, which is fastest but unsupported.

It plans 16 GB of RAM per full guest and about 150 GB per image. The first figure matches public-repository runners; the second is the build disk, not the space used.

- **HCS:** the schema has `SaveType: AsTemplate` and `RestoreState.TemplateSystemId` for cloning from a saved system ([HCS schema](https://learn.microsoft.com/en-us/virtualization/api/hcs/schemareference), [2024-10-17]). However, hcsshim removed its cloning support in [PR #1740](https://github.com/microsoft/hcsshim/pull/1740) ([2023-05-03]): "never actually utilized".
- **QEMU with WHPX** blocks migration, and so `savevm` snapshots, on every VM (from QEMU's source, `whpx-all.c`).
- **Windows Sandbox** starts a disposable VM in "a few seconds" but allows one instance at a time and documents no save and restore.
