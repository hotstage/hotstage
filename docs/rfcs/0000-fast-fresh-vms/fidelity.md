# Fidelity analysis: a clone against a freshly booted runner

Supporting material for [RFC 0000: Fast fresh VMs](../0000-fast-fresh-vms.md). It lists every difference the spike found, or that the design implies, between a job VM cloned from a parked template and one booted fresh. For each one it gives the hook that removes it, or the fidelity report item that discloses it. The evidence is the spike's [clone-versus-cold-boot comparison](measurements.md#clone-versus-cold-boot) and [uniqueness probe](measurements.md#uniqueness).

The comparison baseline is a freshly booted Hotstage VM from the same image. Differences between that and GitHub's own runner are not caused by cloning, and are out of scope here. They include the guest kernel (`linux-generic` against GitHub's `linux-azure`), the Azure datasource and agent, and the hardware. They are covered by the image-parity check (R08) and are reported in every mode.

## How to read the tables

- **Hook:** the uniqueness hook (see the RFC's [design](../0000-fast-fresh-vms.md#per-job-identity-and-uniqueness-hooks)) makes the clone's value unique and fresh. Nothing is reported.
- **Report:** the difference stays and the fidelity report lists it, with the code given.
- **Both:** the hook fixes what it can, and the report states what remains.

A difference is "observable within one job" if a job can see it without comparing itself with other jobs. Most clone differences are visible only by comparing two jobs, or by looking at the past before the job started.

## Identity

| Item | In a clone without the hook | Hook action | Treatment | Observable within one job? |
| --- | --- | --- | --- | --- |
| Kernel RNG state | Reseeded by the VM generation ID device on restore; the spike checks the reseed in each clone ([measured](measurements.md#uniqueness)) | Mix host randomness in, then `RNDRESEEDCRNG` | Hook | No |
| User-space RNG state in processes that ran before parking (Docker, systemd, chrony) | Same in every clone; nothing reseeds them | None possible without restarting them | Report `clone.process-rng-shared`; restarting Docker per job is a measured option | No |
| `/etc/machine-id` | The template's | Write a new random ID | Both: running processes (PID 1, journald) keep the cached old ID until restarted; report `clone.machine-id-late` | Yes: the journal's folder name is the template's ID |
| `boot_id` | The template's, read-only in the kernel | Can't be changed; a bind mount over `/proc/sys/kernel/random/boot_id` would hide it, but processes that already read it keep the old value | Report `clone.boot-id-shared` | No (only across jobs) |
| Hostname | The template's | Set per job | Hook | No |
| SSH host keys | The template's | Delete, `ssh-keygen -A`, restart sshd | Hook | No |
| cloud-init instance ID | The template's | Not changed: rerunning cloud-init's per-instance modules would redo the boot work the clone avoids | Report `clone.instance-id-shared` | Yes, if the job reads `/var/lib/cloud` |
| MAC and IP address | The template's | Not changed: each clone has its own isolated network, so they never collide | Report `clone.network-identity-shared` | No |
| DHCP lease and client ID | The template's lease; the client ID derives from the template's machine ID | `networkctl renew` | Both | No |
| Docker engine ID | Baked into the image at build time, so identical in cold boots too | None | Image item (not caused by cloning) | No |
| TCP Fast Open server key | Same in every clone ([measured](measurements.md#shared-kernel-secrets)) | Set a new key with `sysctl -w` | Hook | No |
| Kernel address space layout (KASLR) and the layout of processes that ran before parking | Same in every clone | None | Report `clone.memory-layout-shared`; see the RFC's [security section](../0000-fast-fresh-vms.md#security-and-privacy-considerations) | No |

## Time

| Item | In a clone without the hook | Hook action | Treatment | Observable within one job? |
| --- | --- | --- | --- | --- |
| Wall clock | QEMU: behind by the time the template was parked (6,082 s in the spike), and chrony's `makestep 1 3` doesn't step it. Cloud Hypervisor: within 0.3 s, but not exact ([measured](measurements.md#uniqueness)) | Step to the host's time before the runner starts, then `chronyc makestep` | Hook (required: the runner signs JWTs with this clock) | Yes, without the hook |
| Uptime (`/proc/uptime`), boot time (`btime`) | Counts from the template's boot. QEMU leaves the parked time out; Cloud Hypervisor counts it, so a clone's uptime includes hours of parking ([measured](measurements.md#uniqueness)) | None possible | Report `clone.uptime` with the template's age | Yes |
| Boot log, `journalctl -b`, `systemd-analyze` | Show the template's boot, not this job's | None | Report `clone.boot-record` | Yes |
| Process start times (`ps -o lstart`) of services | Before the job's VM was created | None | Part of `clone.uptime` | Yes |

## System state

The clone-versus-cold-boot comparison covers installed packages, the runner's environment, running units, mounts, kernel command line, loaded modules, network configuration, `/etc` and `sysctl`. Its results, with the noise between two cold boots taken out, are in [measurements.md](measurements.md#clone-versus-cold-boot). Expected differences, each confirmed or refuted there:

- **Packages, kernel command line, modules and mounts:** identical, because the clone and a cold boot come from the same image and kernel.
- **Units:** units that run once at boot have finished in both. Any timer that fired in the template is also behind schedule in the clone.
- **`/etc`:** files written by the hook (`machine-id`, `hostname`, SSH host keys) differ by design. Files written by cloud-init's per-instance modules carry the template's values.
- **`sysctl`:** counters and random values differ between any two boots. The template's values otherwise carry over.

## Performance

| Item | Effect | Treatment |
| --- | --- | --- |
| Guest page cache | Warm from the template's boot and warm-up: faster first reads than a cold boot | Report `clone.warm-cache`. This is the point of the design, and GitHub's runners are not cold either (their VMs are provisioned before assignment) |
| Host page cache shared between clones | Pages a clone hasn't written come from shared memory | Disclosed under `clone.memory-shared`; see security |
| Memory faults on first write | Each clone pays a copy-on-write fault the first time it writes a page | Not reported; measured in [density](measurements.md#density) |

## The fidelity report

A job that runs on a clone gets one summary line and the item codes above, for example:

```text
VM: clone of template ubuntu-26.04/20261213.1 (parked 2h 14m ago, variant A)
  clone.uptime            uptime and boot time count from the template's boot
  clone.boot-id-shared    boot_id is shared with other jobs from this template
  clone.machine-id-late   machine ID changed after boot; the journal keeps the template's
  ...
```

In full-fidelity mode with `--cold`, the VM is booted for the job, and none of the `clone.*` items apply.
