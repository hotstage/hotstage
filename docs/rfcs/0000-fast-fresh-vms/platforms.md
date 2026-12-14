# macOS and Windows guests

Supporting material for [RFC 0000: Fast fresh VMs](../0000-fast-fresh-vms.md). The spike ran on Linux only, so everything here is design and hypothesis, to be tested by P1-08 (macOS) and P1-09 (Windows). The sources are in [prior-art.md](prior-art.md#macos-and-windows). Two internal research runs fed this file:

- research R09, Hotstage project, 13 Dec 2026 (partial run), for macOS;
- research R10, Hotstage project, 13 Dec 2026, for Windows.

Each of their points is a **hypothesis** unless a primary source is cited next to it.

## macOS

### Baseline: APFS clone and cold boot

The default for macOS is not a memory fork. It is:

1. Keep a golden guest, parked shut down (not saved) after its first-boot setup.
2. For each job, make an APFS clone of its disk (a copy-on-write file copy that takes well under a second), with its own machine identifier and auxiliary storage. Apple's sample says "Each VM needs its own machine identifier and auxiliary storage."
3. Cold boot the clone, then inject identity and the JIT config, as on Linux.

R09 cites one third-party report of about 30 s from clone to a responsive guest on an M4 (**hypothesis**). The closest primary figure found is 22 s from boot to a passing SSH check on an AWS mac-m4 host, with the clone itself taking 0.13 s. M1 is unmeasured.

This keeps the benefit of copy-on-write disks without depending on saved state.

### Saved-state restore: an optional extra

Apple's Virtualization framework can save a paused VM and restore it (macOS 14 and later). It is an optional extra for macOS in this design, not the default, because of these constraints:

- **Same configuration.** A restore fails if the file is "incompatible with the current configuration". R09 says the machine identifier and device order must match; Tart's PR #1401 shows device order mattering, with a Linux guest. Neither is documented by Apple (**hypothesis**).
- **One identity per running guest.** Apple says "Two VMs running concurrently shouldn't use the same identifier", and its sample deletes the save file after restoring. Whether two concurrent restores of one saved state work at all is unknown. **P1-08 test:** restore one state twice at once, with the same and with different identifiers.
- **Host session.** R09 says the host needs an unlocked user session and, since macOS 15, an unlocked login keychain before VZ starts a VM. Tart's FAQ calls the keychain "an undocumented requirement"; Apple documents neither. A headless build host therefore needs auto-login or a `security unlock-keychain` step, which is a security trade-off the P1-08 design must state.
- **Per-host files.** Saved-state files are "hardware encrypted" and can't be restored by another Mac or user account (WWDC23 session 10007). So templates are built per host, never shipped.
- **Memory.** UTM #8211 reports a restored 20 GB guest at 25 to 28 GB of host memory footprint within 2 minutes, against 20.5 GB after a cold boot, growing over hours. Most of the excess is compressed or swapped memory, and resident memory was no higher in one reproduction. **P1-08 test:** measure footprint and resident memory after restore and after a cold boot, on M1 and M4. Until then, macOS warm pools are unproven.

Per-clone identity (SSH host keys, hostname, MAC address, JIT config) is injected after restore or boot, as on Linux.

### Two-guest limit

The macOS licence allows "up to two (2) additional copies or instances" per Mac, and the framework enforces two running macOS guests. So:

- **Pre-warming is capped at two guests per Mac,** including the one running a job. One job can run while one clone waits.
- **Whether a suspended or saved guest counts** as an instance is not stated in the licence. That is a question for counsel, not for this RFC. Until it is answered, Hotstage counts saved guests as instances.
- **Step checkpoints are costly on macOS:** each one writes the guest's full RAM state, and each may count against the limit.

### macOS 27

- **`VZMacGuestProvisioningOptions`** creates a user on first boot, with optional auto-login and SSH. It needs macOS 27 in the guest; the API is macOS 27 and later on the host. It makes golden-guest builds scriptable without clicking through Setup Assistant.
- **DiskImageKit** stacks read-only base images with overlay layers that "enable copy-on-write snapshots", and lets "read-only layers be shared by multiple concurrent stacks" (WWDC26 session 224). It is a possible copy-on-write base for job disks that doesn't depend on APFS clones. The session says nothing about saved state.

### Testing

Depot's macOS runners can't host any of these tests: Depot documents no nested virtualisation for macOS. P1-08 needs real Mac hardware with a GUI session: an M1 and an M4.

## Windows

### The constraint: SID uniqueness

[KB5070568](https://support.microsoft.com/help/5070568) (21 Oct 2025) says SID uniqueness through Sysprep is required for duplicating Windows 11 24H2/25H2 and Windows Server 2025 installs from the August 2025 updates on. Machines that share a SID fail Kerberos and NTLM authentication with each other, and Microsoft's fix is to rebuild them.

A memory fork of a booted, specialised Windows guest copies its SID into every clone, so **restoring many clones from one specialised saved template is unsupported**. Running Sysprep again on a deployed clone is not supported either.

### Options compared

| Option | Per-job start | SID unique? | Supported? | Cost |
| --- | --- | --- | --- | --- |
| 1. Specialise per job: copy a generalised image, boot, specialise | 1 to 3 min (R10, **hypothesis**) | Yes | Yes | Slow; nothing parked |
| 2. Single-use pool (R10): clones of a generalised base, each booted and specialised once, parked, used once | Restore time (as Linux, **hypothesis**) | Yes | Yes | Each member is a full specialised guest: about 16 GB RAM if kept running, or its RAM state and disk delta if parked |
| 3. Shared saved state: many clones of one specialised template | Restore time | No | No | Least; but every clone shares the SID |
| 4. Fork before the SID (this RFC, below) | Restore plus the rest of specialize | Yes | Undocumented | One parked template |
| 5. Pool minted from option 4 (this RFC, below) | Restore time | Yes | Undocumented | Disk deltas only |

Option 3 is ranked last and not offered. Its failures are between duplicate-SID machines, and an isolated standalone job VM may never meet one, but Microsoft's only remedy is to rebuild, and a user could not tell when a job had hit it.

R10 recommends option 2, with a unique MAC address and VM generation ID per clone and a time resync after restore. It plans 16 GB of RAM per full guest and about 150 GB per image. GitHub's hosted Windows runners have 16 GB on public repositories and 8 GB on private ones. runner-images builds Windows Server 2025 on a 150 GB disk, which is the build disk, not the space used.

### Proposal: fork before the SID exists, then mint ahead

This applies the Linux rule (park before any identity exists, mint identity per clone) to Windows. Everything here is a **hypothesis** for P1-09.

**Tier 0: a template parked at the start of specialize.**

1. Build the base image and generalise it (`sysprep /generalize /oobe /mode:vm`). A generalised image has no machine SID; Windows creates one in the specialize pass of the next boot.
2. Boot it once. First-boot hardware setup runs before specialize.
3. Stop it early in specialize, before the SID is created. The hook is a blocking command in `unattend.xml` that tells the host it has been reached. The host parks the VM while the command waits.
4. For each clone: restore with a new VM generation ID and MAC address, then release the command. Specialize continues and creates the clone's own SID. The clone resyncs its clock, receives its JIT config and starts the runner.

Each clone is specialised exactly once, from a generalised state, which is what Microsoft's duplication rules require. What is undocumented is copying a VM during specialize. So the RFC calls this "SID-unique, support status undocumented", not "supported".

What Microsoft documents, and what it doesn't:

- **Documented:** the SID is created in specialize: "After the Windows image boots for the first time, the specialize configuration pass runs. During this pass, unique security IDs (SIDs) are created" ([How configuration passes work](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/how-configuration-passes-work), [2022-03-16]).
- **Documented:** `Microsoft-Windows-Deployment` `RunSynchronous` commands run "in the system context in the specialize configuration pass", and "each command must finish before the next command runs" (unattend reference, [2021-03-18]).
- **Not documented:** where in specialize the SID is created, whether `RunSynchronous` runs before that, and whether the rest of specialize waits for it. The order of components within a pass isn't documented at all. So the stop point may turn out to be after the SID, in which case Tier 0 fails, and only a test can tell.
- **Checkable:** Windows records the setup state (`IMAGE_STATE_UNDEPLOYABLE` while a pass runs) and logs the pass's order in `%WINDIR%\Panther\setupact.log`, so a test can confirm where the snapshot was taken.
- **No prior art found** for forking a VM part-way through specialize. The nearest is Windows Sandbox, which boots once, saves its memory and device state, and restores that instead of booting ([Windows Sandbox blog](https://techcommunity.microsoft.com/blog/windowsosplatform/windows-sandbox/301849), [2018-12-18]), but runs one instance at a time. VMware Horizon instant clones and Citrix MCS also clone from a running or prepared parent, and Citrix documents that MCS machines "share an identical machine SID" ([CTX226711](https://support.citrix.com/article/CTX226711), n/d).

To verify before relying on it:

- that a hook exists before the SID is created, and runs and blocks there;
- whether specialize forces a reboot before the runner can start;
- that nothing machine-unique (keys, credentials, activation) is created before the stop point;
- that Windows' CNG reseeds from the new VM generation ID, which Microsoft's 2012 paper says it does.

**Tier 1: a pool minted from Tier 0, parked on disk.**

Tier 0 still pays for the rest of specialize on every job. To move that off the critical path:

- When the host is idle, restore Tier 0, let specialize finish, and park the result.
- Each member's memory file is a reflink of Tier 0's, and its disk an overlay (qcow2 on KVM, differencing VHDX on Hyper-V) on Tier 0's. So a member costs only the delta specialize wrote, not a full guest, and no RAM until it is used.
- A job restores one member: the same fast path as a Linux clone, plus a clock resync and the JIT config.
- Each member is used once and deleted. If the pool is empty, Hotstage falls back to Tier 0 (slower but SID-unique), never to option 3.

So warm starts never wait on Sysprep. SID uniqueness is bought ahead of time with idle CPU and cheap disk. As far as the sources gathered show, both parts are new: moving the fork point to just before identity is minted, and storing single-use pool members as copy-on-write deltas of one template.

### Backends

- **KVM hosts:** QEMU with qcow2 overlays and `-device vmgenid`, as on Linux.
- **Windows hosts:** QEMU with WHPX blocks migration and `savevm` on every VM (from QEMU's source), so it can't save state. Hyper-V can save and import (`Import-VM -Copy -GenerateNewId`, a full copy). HCS's `AsTemplate` cloning was removed from hcsshim as "never actually utilized". Windows Sandbox allows one instance at a time. On Windows hosts, option 1 or a Hyper-V pool is the starting point for P1-09.

### P1-09 tests

1. Where the SID is created within specialize, and whether a blocking hook runs before it.
2. Time from restoring Tier 0 to runner listening, with and without the specialize reboot.
3. The size of each Tier 1 member's delta, memory and disk.
4. That two clones from Tier 0 have different SIDs, and authenticate to each other over SMB.
5. The clock after restore: what Hyper-V's time service corrects (forward only), and under QEMU.
