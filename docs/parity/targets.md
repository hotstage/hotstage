# Parity targets

This document sets the parity rates Hotstage must reach at each phase of the project, how they are measured, and the conditions a measurement must meet to count. It also records the decisions on the parity specification that its maintainer approves with this document.

- **Status:** approved by the maintainer (unit P0-13, pull request #12), with follow-ups from unit P0-14. Nothing measures them yet: the tooling is built in phase 3.
- **Spec version:** `parity-spec/3`. The rates are defined in [The parity rate](parity-rate.md).
- **Corpus:** corpus v1, 200 active entries, format 1.2, as of commit `000caa3`.

## How targets are measured

1. **Mode.** Every target is measured in full-fidelity mode, unless it says otherwise. Fast-mode and hybrid-mode rates are reported separately and never pooled with full-fidelity rates ([Modes](parity-rate.md#modes)).
2. **The bar is the point estimate.** A target is a rate over a named subset of the corpus. It holds in a suite run when the rate's point estimate, *M* / *J*, is at or above the target. The 95% Wilson interval is reported beside it ([The formula](parity-rate.md#the-formula)), but isn't used as the bar: neither its lower nor its upper bound decides whether a target holds.
3. **Met means held.** A target is **met** when it holds in the stated number of consecutive suite runs. A suite run that doesn't finish, or that fails the [measurement conditions](#measurement-conditions), breaks the sequence; the count starts again.
4. **Cadence.** A suite run is a local run compared against the stored baselines: it uses no GitHub volume, and can run nightly ([The parity rate](parity-rate.md)). Reference runs happen separately, in release and weekly [reference cycles](runs.md#reference-cycles). How often suite runs happen is set in unit P2-14, not here. A daily cadence isn't assumed: at 3 VMs in parallel, the Linux reference host finishes a suite run within 24 hours only if the mean job takes about 6 minutes or less ([Concerns](#concerns), 9).
5. **Entry parity per platform.** A target on the entries of one operating system and architecture is a target on their [slices](parity-rate.md#by-operating-system-and-architecture): the job units of each entry that run there, combined by the entry-level order. An entry with Linux and Windows jobs counts once in the Linux subset and once in the Windows subset. Entry signals (the trigger decision, artifacts) belong to no slice, so a per-platform rate doesn't judge them; the full-corpus entry parity does.
6. **Job parity.** Each target's job parity is the **entry-weighted job parity** over the same slices: the mean, over the subset's slices, of each slice's share of matching job units. It is the progress measure the specification recommends ([Entry-weighted job parity](parity-rate.md#entry-weighted-job-parity)). The raw job parity, with its Wilson interval, is reported beside it.
7. **What is compared.** The signals of [Units and signals](units-and-signals.md), except **step summaries**, which are left out of every target until a spike finds a way to read them on GitHub ([Step summaries](units-and-signals.md#step-summaries)).
8. **Egress.** Any target that depends on recording network egress applies to Linux jobs only at first, because the recording mechanism is expected on Linux first ([Safety](runs.md#safety-requirements-for-reference-runs)).
9. **Subsets by phase.** A phase's subset holds the entries whose every [feature](../../corpus/features.yaml) belongs to that phase or an earlier one, by the [feature-to-phase mapping](#feature-to-phase-mapping). An entry with no features belongs to phase 3.

## The targets

| Target | Subset | Entry parity | Job parity | Held for | Also |
| --- | --- | ---: | ---: | --- | --- |
| Phase 3 (alpha) | Linux x64 entries whose features are all in phase 3 scope | 80% | 90% | 7 consecutive suite runs | |
| Phase 4 | Linux x64 entries whose features are all in phase 3 or 4 scope | 85% | 92% | 7 consecutive suite runs | |
| Phase 5 | Linux x64 entries that use no phase 8 feature | 85% | 93% | 7 consecutive suite runs | No ignored workflow keys |
| Phase 6 | macOS entries | 80% | 90% | 7 consecutive suite runs | |
| Phase 7 | Windows entries | 75% | 88% | 7 consecutive suite runs | |
| Phase 8 (indicative) | Entries with the `oidc` feature, in hybrid mode | All OIDC entries match; 95% once there are 30 | none | 7 consecutive suite runs | Local-issuer mode reported only |
| 1.0 | The full current corpus: Linux, macOS, Windows | 92%, 88%, 85% | 97%, 95%, 93% | 30 consecutive suite runs | No single suite run in which more than 2 entries of an OS subset change from match to another category |

Notes on the table:

- **Held for.** The proposal states 7 runs for phase 3 and 30 for 1.0. For phases 4 to 8 it states none; 7 is assumed here, as for phase 3 ([Concerns](#concerns)).
- **Platforms.** "Linux x64" means jobs on GitHub's Linux x64 labels; "macOS" means macOS arm64 (Apple silicon) jobs; "Windows" means Windows x64 jobs. The 1.0 targets use the same three.
- **Phase 5 subset.** It leaves out the 36 Linux x64 entries that use a phase 8 feature (`github-token-api` or `oidc`), whose features come later: 152 entries. Their results are reported. The 1.0 Linux target uses all 188 Linux x64 entries.
- **1.0 scope.** The 1.0 targets cover the Linux x64, macOS arm64 and Windows x64 slices. The Linux arm64 (17), Windows arm64 (8) and macOS x64 (10) slices are reported with no target. The macOS x64 (Intel) slice is reported until GitHub's Intel macOS images end in 2027, and its entries are then removed from the corpus: GitHub's [changelog of 19 September 2025](https://github.blog/changelog/2025-09-19-github-actions-macos-13-runner-image-is-closing-down/) says it will stop supporting x86_64 on macOS after the macOS 15 image is retired in autumn 2027 (the exact date is unconfirmed; GitHub's runner reference also lists `macos-26-intel`, checked on 2026-12-13).
- **No ignored workflow keys** (phase 5). Every key of GitHub's workflow syntax that appears in a Linux x64 entry is either acted on as GitHub does, or named in the fidelity report as skipped or different. A key that Hotstage reads past without doing anything, and without saying so, fails the condition, whatever the rates.
- **Phase 8.** The target is **indicative** until the corpus has at least 30 entries with the `oidc` feature; until then, it is that **all OIDC entries match in hybrid mode** (5 of 5 today). From 30 entries, it is 95% entry parity. OIDC tokens in hybrid mode come from GitHub, so their claims can match. In local-issuer mode, Hotstage issues its own tokens, whose issuer and claims differ from GitHub's by design: that mode's rate is reported, with no target.
- **Figures that depend on flakiness** (how many units are flaky and left out, the rates of mismatch and extension runs, the run volume) are estimates today. They will be restated with intervals from the empirical pilot that research run R05 designs.
- **The 1.0 change rule.** No single suite run in which more than 2 entries of an OS subset change from match to another category. Each of the 30 runs is compared with the suite run before it, one OS subset at a time (Linux x64, macOS arm64, Windows x64), and any category other than match counts, flaky and reference error included. **No fresh baseline** doesn't count: a volatile entry is judged only in the suite runs of reference cycles, so it is compared with the last suite run that judged it. Counting entries rather than points treats the three subsets alike, whatever their size.

**Reported, with no target until a later decision:**

- **Fast mode**, on every subset.
- **arm64 jobs**: Linux arm64 and Windows arm64 slices.
- **x64 jobs on arm64 hosts** ([Measurement conditions](#x64-jobs-on-arm64-hosts)), which includes macOS x64 jobs on Mac computers with Apple silicon.
- **Linux x64 entries with phase 8 features**, until 1.0.

## Measurement conditions

A suite run counts toward a target only if it meets these conditions. A run that doesn't is still reported, with the condition it failed.

### Reference hosts

Targets are measured on **reference hosts** that match the job's operating system and architecture:

| Jobs | Host | The project's host today |
| --- | --- | --- |
| Linux x64 | An x64 Linux host | AMD Ryzen 9 5900X, 12 cores and 24 threads, 64 GB of RAM, nested KVM on, running Arch Linux. This is the Linux parity reference host |
| Windows x64 | An x64 Windows host | Windows 11 Pro, on a second SSD of the same machine, started instead of Linux (dual boot) |
| macOS arm64 | An Apple silicon Mac | Two Mac computers with the M1 chip and 8 GB of RAM each. They are minimum-specification references only |

The two 8 GB Mac computers can't run a GitHub-sized macOS virtual machine (7 GB, below) and leave room for the host, so **macOS targets can only be measured once a Mac able to host GitHub-sized macOS guests is available**. One will be sourced before phase 6. Until then, macOS results from the M1 Mac computers are reported, with their VM size, and don't count.

Because the Linux and Windows hosts are one machine, a Linux suite run and a Windows suite run can't happen at the same time.

### Virtual machine size

Each job's virtual machine has the vCPUs and RAM of GitHub's **standard hosted runner for public repositories** with the same label: a **GitHub-sized VM**. GitHub documents these sizes in [GitHub-hosted runners reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners), "Standard GitHub-hosted runners for public repositories", checked on 2026-12-13:

| Runner | Labels | vCPU | RAM | SSD |
| --- | --- | ---: | ---: | ---: |
| Linux x64 | `ubuntu-latest`, `ubuntu-26.04`, `ubuntu-24.04`, `ubuntu-22.04` | 4 | 16 GB | 14 GB |
| Linux x64, slim | `ubuntu-slim` | 1 | 5 GB | 14 GB |
| Linux arm64 | `ubuntu-26.04-arm`, `ubuntu-24.04-arm`, `ubuntu-22.04-arm` | 4 | 16 GB | 14 GB |
| Windows x64 | `windows-latest`, `windows-2025`, `windows-2025-vs2026`, `windows-2022` | 4 | 16 GB | 14 GB |
| Windows arm64 | `windows-11-arm`, `windows-11-vs2026-arm` | 4 | 16 GB | 14 GB |
| macOS arm64 | `macos-latest`, `macos-26`, `macos-15` | 3 (M1) | 7 GB | 14 GB |
| macOS x64 (Intel) | `macos-26-intel`, `macos-15-intel` | 4 | 14 GB | 14 GB |

The same page says nested virtualisation isn't supported on the macOS arm64 runners, because of a limit of Apple's Virtualization framework. Private repositories get smaller Linux and Windows runners (2 vCPU, 8 GB); the corpus is public, so the public sizes apply. GitHub changes these sizes from time to time: check the page before each phase is assessed, and record the date.

**What this means for hosts.** A host needs each VM's RAM plus room for itself: the hypervisor, Hotstage's own services (the API, artifact and cache services), the image store and the page cache. Taking 16 GB as that room, which is a working figure to measure in phase 3:

- **Linux reference host:** 3 GitHub-sized Linux x64 VMs in parallel: 48 GB for the VMs and 16 GB for the host, and 12 of its 24 threads. A fourth would take the host's last 16 GB. Service containers run inside the job's VM, so they take no extra host RAM.
- **Windows x64 jobs** need the same, 16 GB per VM: 3 in parallel on the same machine, started as Windows.
- **macOS arm64 jobs** need 7 GB per VM: a Mac needs at least 16 GB of RAM to run one with room for macOS and Hotstage.

**When a host can't fit a GitHub-sized VM,** the run uses a smaller VM. The fidelity report states the VM's vCPUs and RAM, and the result is reported but doesn't count toward any target. A VM larger than GitHub's doesn't count either: machine size can reach compared values, such as a core count ([Differences that are never ignored](normalisation.md#differences-that-are-never-ignored)).

### x64 jobs on arm64 hosts

An x64 job on an arm64 host, such as a Linux x64 job on an Apple silicon Mac, has two paths ([research R04](#sources)):

- **Rosetta user-space translation:** an arm64 Linux guest in which Rosetta translates x64 programs. There is no x64 kernel and no `/dev/kvm`. This path counts as **fast mode**.
- **Full x64 emulation:** an x64 guest, emulated. Exact but slow. This path counts as **full fidelity**.

Results of x64 jobs on arm64 hosts are reported by path ([Breakdowns](parity-rate.md#by-host-and-virtual-machine)), with no target until a later decision.

### Virtualisation inside the job

Entries that need `/dev/kvm` inside the job, such as Android emulator jobs, are measured only on hosts with nested virtualisation. Elsewhere, Hotstage declares the job skipped, so it counts as **unsupported**, and the fidelity report says why. On Mac computers, a Linux guest gets nested `/dev/kvm` only on M3 or later (R04); the Linux reference host has nested KVM on. One entry also needs WSL 2 inside a Windows job, which needs nested virtualisation on the Windows host in the same way; the same rule applies to it.

## Subsets

[`tools/corpus/subsets.py`](../../tools/corpus/subsets.py) counts the subsets. It reads each entry's workflow at its pinned commit, and the reusable workflows and local actions its covered jobs use, and expands matrices the way the corpus harvest did. Run `python3 tools/corpus/subsets.py --check docs/parity/targets.md` to check that the tables below match it, and `--write` to update them. A subset with fewer than 30 entries is flagged as **indicative only**, with the number of entries it would need to reach 30.

"Entries" counts slices, "jobs" counts covered job ids (and jobs of called reusable workflows) with a unit on that platform, and "job units" counts matrix legs: the denominators of entry and raw job parity, before flaky entries and reference errors are left out. Job units of matrices built at run time can't be counted from the workflow; those entries are listed, and count as entries on the platforms they list, so their job units are a lower bound. The last table counts the entries that use workflow syntax this specification doesn't cover yet ([Not yet covered](open-questions.md#not-yet-covered)).

The mapping below assigns each feature to the phase that implements it. Phases 6 and 7 are about operating systems, not features, so no feature maps to them. Where a feature could belong to two phases:

- **Static matrices** are in phase 3, because expanding a matrix written in the workflow is needed to run most workflows at all; matrices built at run time, and `fail-fast` and `max-parallel`, act across jobs, so they are in phase 5 with the rest of the job graph.
- **`container-job`** is in phase 4 with `services`: both run containers beside the job's steps through the runner's container support.
- **`permissions`** is in phase 3: without API calls, the token's scope only affects checkout, which phase 3 needs. **`github-token-api`** is in phase 8, with identity: it needs the token to be accepted by an API that answers as GitHub does.

<!-- subsets:start -->

### Feature-to-phase mapping

| Phase | Features |
| --- | --- |
| 3 | `matrix`, `matrix-include-exclude`, `conditionals`, `status-functions`, `continue-on-error`, `timeouts`, `permissions`, `background-steps`, `run-defaults`, `shell-pwsh`, `shell-powershell`, `shell-cmd`, `shell-python`, `shell-sh`, `custom-shell`, `workflow-commands`, `step-outputs`, `github-env`, `github-path`, `step-summary`, `javascript-action`, `docker-action`, `composite-action`, `local-action`, `expression-functions`, `hash-files`, `event-payload`, `event-filters`, `dispatch-inputs`, `local-run-guard`, `git-history`, `git-submodules`, `git-lfs`, `secrets`, `variables`, `docker-in-job`, `setup-toolchain`, `preinstalled-tools`, `system-packages` |
| 4 | `artifacts`, `cache`, `services`, `container-job` |
| 5 | `job-dependencies`, `job-outputs`, `dynamic-matrix`, `matrix-controls`, `reusable-workflow`, `concurrency`, `environments` |
| 8 | `github-token-api`, `oidc` |

### By operating system and architecture

| OS | Arch | Entries | Jobs | Job units (legs) |
| --- | --- | ---: | ---: | ---: |
| linux | x64 | 188 | 309 | 508 |
| linux | arm64 | 17 | 17 | 20 |
| macos | arm64 | 46 | 58 | 84 |
| macos | x64 | 10 | 10 | 10 |
| windows | x64 | 47 | 59 | 92 |
| windows | arm64 | 8 | 8 | 8 |

All active entries: 200, with 722 job units whose platform is known.

### By phase scope

| Phase scope | Linux x64 | macOS arm64 | Windows x64 | Linux arm64 | macOS x64 | Windows arm64 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 59 / 62 / 64 | 4 / 4 / 4 | 1 / 1 / 1 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 4 | 21 / 23 / 26 | 4 / 4 / 4 | 3 / 3 / 3 | 1 / 1 / 1 | 0 / 0 / 0 | 0 / 0 / 0 |
| 5 | 72 / 154 / 315 | 26 / 36 / 50 | 28 / 38 / 59 | 10 / 10 / 12 | 6 / 6 / 6 | 4 / 4 / 4 |
| 8 | 36 / 70 / 103 | 12 / 14 / 26 | 15 / 17 / 29 | 6 / 6 / 7 | 4 / 4 / 4 | 4 / 4 / 4 |

Each cell: entries / jobs / job units.

### Target subsets

| Target | Subset | Entries | Jobs | Job units | Flag |
| --- | --- | ---: | ---: | ---: | --- |
| Phase 3 | Linux x64, features in Phase 3 | 59 | 62 | 64 | no |
| Phase 4 | Linux x64, features in Phases 3-4 | 80 | 85 | 90 | no |
| Phase 5 | Linux x64, no Phase 8 features | 152 | 239 | 405 | no |
| Phase 6 | macOS arm64, all | 46 | 58 | 84 | no |
| Phase 7 | Windows x64, all | 47 | 59 | 92 | no |
| 1.0 | Linux x64, all | 188 | 309 | 508 | no |
| 1.0 | macOS arm64, all | 46 | 58 | 84 | no |
| 1.0 | Windows x64, all | 47 | 59 | 92 | no |
| Phase 8 | entries with `oidc`, any platform | 5 | 7 | 20 | indicative only: needs 25 more |

### Other readings of the mapping

| Reading | Phase 3 subset | Phase 3-4 subset |
| --- | ---: | ---: |
| Static matrices in Phase 5 | 53 | 68 |
| `github-token-api` in Phase 3 | 64 | 86 |
| `permissions` in Phase 8 | 42 | 59 |

### Job units that can't be counted from the workflow

- `artart222--codeart--packs`: linux (matrix built at run time)
- `carrino--coq-bbb4--ci`: closeout-changed-shard (matrix built at run time)
- `clj-commons--rewrite-clj--libs-test`: libs-test (matrix built at run time)
- `fluent--fluentd--test`: test-windows-service (matrix built at run time)
- `hynek--build-and-inspect-python-package--ci-supported-pythons`: test-free-threaded-pythons (matrix built at run time); test-supported-pythons (matrix built at run time)
- `magit--magit--compile`: compile/main (matrix built at run time)
- `magit--magit--test`: test/main (matrix built at run time)
- `nix-community--nixos-wsl--on-push`: tests/tests (matrix built at run time)
- `phpmyadmin--phpmyadmin--test-selenium`: selenium (matrix built at run time)
- `santiagodaros--cloud-rosetta-stone--ci`: terraform (matrix built at run time)
- `threedotslabs--watermill--pr-examples`: validate (matrix built at run time)

### Entries that need virtualisation inside the job

| Entry | Needs | Platforms | Matched |
| --- | --- | --- | --- |
| `beeware--briefcase-android-gradle-template--ci` | /dev/kvm | linux x64, macos arm64, windows x64 | `KVM`, `kvm` |
| `nix-community--nixos-wsl--on-push` | WSL 2 or Hyper-V | linux arm64, linux x64, windows x64 | `wsl --update` |

### Workflow syntax not covered yet

| Syntax | Entries |
| --- | --- |
| step `background`, `parallel`, `wait`, `wait-all`, `cancel` | `algofoogle--ttgf0p2-raybox-zero--gds`, `dockur--macos--test`, `npgsql--efcore-pg--build`, `stablyai--orca--cloud-verify`, `wp-cli--wp-cli-bundle--code-quality` |
| `$/` self-repository reference | none |
| `cache-mode` | none |
| concurrency `queue: max` | none |
| workflow lockfile | `django-commons--django-pipeline--test`, `ente--ente--change-approval`, `lichess-org--lila--translation-dest-guard` |

Entries that use any of them: 8.

<!-- subsets:end -->

## What each target means in entries

Assuming no flaky or reference-error entries, so that every entry is judged:

| Target | Entries | Must match | May miss | Wilson interval at the bar | One entry is worth |
| --- | ---: | ---: | ---: | --- | ---: |
| Phase 3, 80% | 59 | 48 | 11 | 69.6% to 89.3% | 1.7 points |
| Phase 4, 85% | 80 | 68 | 12 | 75.6% to 91.2% | 1.3 points |
| Phase 5, 85% | 152 | 130 | 22 | 79.1% to 90.2% | 0.7 points |
| Phase 6, 80% | 46 | 37 | 9 | 66.8% to 89.3% | 2.2 points |
| Phase 7, 75% | 47 | 36 | 11 | 62.8% to 86.4% | 2.1 points |
| Phase 8, all (indicative) | 5 | 5 | 0 | 56.6% to 100% | 20 points |
| 1.0 Linux, 92% | 188 | 173 | 15 | 87.3% to 95.1% | 0.5 points |
| 1.0 macOS, 88% | 46 | 41 | 5 | 77.0% to 95.3% | 2.2 points |
| 1.0 Windows, 85% | 47 | 40 | 7 | 72.3% to 92.6% | 2.1 points |

## Concerns

The maintainer's review of pull request #12, and unit P0-14, resolved some of the concerns first raised here. Each item says where it stands.

1. **Phase 8 is indicative only. Resolved.** The target is labelled indicative, and is "all OIDC entries match in hybrid mode" until the corpus has at least 30 OIDC entries. Five entries have the `oidc` feature today; reaching 30 needs 25 more, which needs a corpus change.
2. **Phase 5 may be out of reach before phase 8. Resolved.** The phase 5 subset now leaves out the 36 Linux x64 entries with a phase 8 feature (33 call the API with `GITHUB_TOKEN`, 3 others use only `oidc`). With them, entry parity could reach at most 152 of 188, 80.9%, if none matched; without them, the subset is 152 entries and 85% is reachable. The 1.0 Linux target still uses all 188.
3. **The phase 3 subset depends on the mapping, and is small workflows. Open.** It has 59 entries but only 64 job units: almost all are single-job workflows. With static matrices in phase 5 it would have 53 entries; with `permissions` in phase 8, 42. All stay above 30, but the alpha target says little about workflows with several jobs.
4. **The 2-point drop rule is strict on macOS and Windows. Resolved.** The rule now counts entries, not points: no suite run in which more than 2 entries of an OS subset change from match to another category. Under the old rule, one entry (2.2 and 2.1 points) was already too many on macOS and Windows, while Linux allowed three.
5. **"Job parity" is read as the entry-weighted job parity. Open.** The proposal says "job parity", and the specification makes the entry-weighted job parity the progress measure, so this document uses it. It has no Wilson interval, which the measurement rules ask for; the raw job parity's interval is reported instead. If raw job parity is meant, the large matrices weigh more: 315 of the 508 Linux x64 job units belong to phase 5 scope entries.
6. **1.0 isn't the full corpus. Resolved.** The document now says that the Linux arm64, Windows arm64 and macOS x64 slices are reported with no target, and that the macOS x64 slice is reported until GitHub's Intel macOS images end in 2027, then removed from the corpus (P0-14).
7. **Phases 4 to 8 state no run count. Open.** 7 consecutive suite runs is assumed.
8. **macOS targets wait for hardware. Open.** Neither M1 Mac can host a GitHub-sized macOS VM, so phase 6 can't be assessed until a larger Mac is sourced.
9. **A daily Linux suite run may not fit in a day. Passed to P2-14.** Targets now count consecutive suite runs, not nightly ones, and P2-14 sets the cadence. A suite run is local and uses no GitHub volume (P0-14), so its cadence is limited only by the reference hosts. The estimate it starts from: at 3 VMs in parallel, the Linux host gets through 508 job units, plus 188 probe jobs, plus up to 2 confirmation runs of each mismatched entry. To finish within 24 hours, the mean job must take no more than about 6 minutes (3 × 1,440 minutes / 696 jobs), before confirmations. Job durations aren't known yet. Linux and Windows share the machine, so their suite runs need a schedule.
10. **Reference run volume. Resolved.** Reference runs no longer follow the suite run's cadence (P0-14). Research run R06's schedule replaces one baseline per nightly suite run: only the R05 pilot (about 531 runs over 5 weeks) until P0-16 or P1-11 answers, then a release cycle per Hotstage release and a weekly sentinel cycle, never nightly. That is about 1,839 workflow runs in 30 days with 3 runs per baseline, or 2,461 with 5, against 3,762 or 5,670 for the rejected nightly schedule ([Reference run volume](runs.md#reference-run-volume)). Whether it is within R03's low-volume limit is still for P0-16 to settle with GitHub.
11. **Nested virtualisation on the Windows host is unchecked. Open.** The WSL 2 entry (`nix-community--nixos-wsl--on-push`) needs it inside a Windows guest. Whether the Windows reference host provides it is to be checked; if not, that entry's Windows slice is unsupported there.

## When a target is missed

- **Before it is met,** the phase's exit stays open. The phase isn't complete until its target is met.
- **After it is met,** a suite run in which the target no longer holds is a regression: the tooling opens an issue (unit P10-07) that names the entries that stopped matching and their differing signals. The phase stays complete; the issue is fixed like any regression.

## How targets change

- A target changes only by pull request, approved by the project's maintainer.
- A corpus version that changes a target's subset restates the target for the new subset, in the same pull request: the new counts, from `tools/corpus/subsets.py`, and either the same rates or new ones with the reason.

## Decisions

These choices about the parity specification are approved when the pull request that adds this document is merged:

1. **The headline measure:** entry parity in full-fidelity mode, over all active entries, with the entry-weighted job parity as the progress measure ([The headline measure](parity-rate.md#the-headline-measure)).
2. **Unsupported units and local errors count as not matching** ([Result categories](results.md#result-categories)).
3. **The flakiness rules, provisionally:** 3 reference runs; on a difference, 2 more local runs and up to 3 more reference runs; local instability counted as a mismatch; quarantine proposed after 3 consecutive flaky suite runs ([The procedure](results.md#the-procedure)). The number of reference runs is a starting rule: it will be recalibrated by the empirical pilot before the corpus runs at scale, and if any stratum of the pilot shows more than 20% disagreement between GitHub's runs, that stratum moves to 5 reference runs. The reason: for a signal that flips with probability *p* in each run, *k* runs show any disagreement with probability 1 − *p*^*k* − (1 − *p*)^*k*; for *p* = 0.10 that is 0.27 with 3 runs and 0.41 with 5, and for *p* = 0.30, 0.63 and 0.83 ([Why three runs](baselines.md#taking-a-baseline)).
4. **Running a prepared commit**, rather than the workflow unchanged, applied in forks of the source repositories ([The prepared commit](runs.md#the-prepared-commit), [The reference organisation](runs.md#the-reference-organisation)).
5. **Refreshing deterministic baselines every 30 days** ([Refreshing a baseline](baselines.md#refreshing-a-baseline)): in practice, in each release cycle, with a weekly sentinel run that keeps an older baseline current only while it agrees with it (P0-14).
6. **Baseline storage** ([Where baselines are stored](baselines.md#where-baselines-are-stored)): results as JSON in a separate public data repository; logs and artifacts in an object store (Cloudflare R2 proposed); and a yearly snapshot with a DOI, on Zenodo. Publishing stays subject to a licence check per source repository before baselines, including logs of third-party workflows, are published ([Open questions](open-questions.md#for-the-reference-collector-p3-03-to-verify)).
7. **The server URL normalisation rule**, [N8](normalisation.md#n8-service-urls): the run's server, API and GraphQL URLs become placeholders on both sides, and the fidelity report names the URL in use. How Hotstage presents its server URL is for unit P2-18.

## Sources

- GitHub's runner sizes: [GitHub-hosted runners reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners), checked on 2026-12-13.
- Research R03 (legal): reference runs use forks, at low volume; the full reference programme waits for an answer from GitHub (P0-16) or counsel (P1-11).
- Research R06 (reference runs): the plan (GitHub Free, no payment method, public repositories), the limits, the schedule of release and weekly cycles, and the estimate of 7.6 hours for a cycle with 3 runs per entry, checked on 2026-12-13. The organisation and its smoke test: [The reference organisation](../reference-org.md).
- Research R04 (virtual machines): the two paths for x64 Linux jobs on Apple silicon, and nested `/dev/kvm` on M3 or later.
