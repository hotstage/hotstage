# The parity rate

The parity rate turns the [result categories](results.md#result-categories) of a suite run into numbers: at entry, job and step level, by operating system, architecture and feature, and per mode. This document gives the formulas and recommends the headline measure. The targets the rate should reach are in [Parity targets](targets.md).

A **suite run** is one local run of every active entry of the corpus, in one Hotstage mode, with one Hotstage version, compared against the stored baselines under one [spec version](README.md#versions-of-this-specification). It uses no GitHub volume: reference runs happen separately, in [reference cycles](runs.md#reference-cycles), and a suite run on the day of a cycle also uses that day's reference runs.

## The formula

For any set of units at one level, count each category:

| Symbol | Count of units that are |
| --- | --- |
| *M* | match |
| *X* | mismatch |
| *E* | local error |
| *U* | unsupported |
| *F* | flaky |
| *R* | reference error |
| *Q* | excluded |
| *N* | no fresh baseline |

The **judged units** are *J* = *M* + *X* + *E* + *U*, and the **parity rate** is

> *P* = *M* / *J*

It is undefined when *J* = 0, and then reported as "n/a", not as 0 or 100%.

Every rate is published with its counts, never alone: *M* of *J*, then *X*, *E* and *U*, and the units left out, *F*, *R*, *Q* and *N*. The **judged share**, *J* / (*J* + *F* + *R*), says how much of the run could be judged at all.

**Why these categories count.** Local errors and unsupported units are in the denominator because a user would not get GitHub's result from them ([principle 6](README.md#principles)). Flaky units and reference errors are out, because the reference gives no single result to compare with. Excluded entries are out because they weren't run, and entries with no fresh baseline because no reference from the same day exists to judge them by.

**Uncertainty.** Every rate is published with its 95% Wilson score interval, so that small groups, such as a feature with 5 entries, aren't over-read. With *p* = *M* / *J* and *z* = 1.96:

> centre = (*p* + *z*² / 2*J*) / (1 + *z*² / *J*)
>
> half-width = (*z* / (1 + *z*² / *J*)) × √(*p*(1 − *p*) / *J* + *z*² / 4*J*²)

The interval is centre ± half-width. It treats units as independent, which they are not quite (jobs of one entry share a cause), so it is a guide, not a guarantee.

## Levels

### Entry parity

*P*(entry) = *M* / *J* over entry units. An entry matches only if every one of its jobs and run-level signals matches ([Combining units](results.md#combining-units)), so each entry is all or nothing, and each counts once, whatever its number of jobs.

### Job parity

*P*(job) = *M* / *J* over job units. **Each matrix leg is one job unit, with weight 1**: an entry whose matrix expands to 25 legs contributes 25 units. This is the raw job-level count, useful to see how many jobs behave, but it gives large matrices a large share.

### Entry-weighted job parity

To give each entry the same weight while still crediting partial progress, the **entry-weighted job parity** averages each entry's share of matching jobs:

> *P*(job, entry-weighted) = (1 / *n*) × Σ over entries *e* of (*M*(*e*) / *J*(*e*))

over the *n* entries with at least one judged job, where *M*(*e*) and *J*(*e*) are the matched and judged job units of entry *e*. The legs of one matrix share their entry's weight, as the web platform's Interop score gives each focus area the same weight however many tests it holds ([Prior art](prior-art.md)). It has no simple confidence interval; it is published with *n*.

### Step parity

*P*(step) = *M* / *J* over step units, each weighted 1. System steps aren't step units ([Step](units-and-signals.md#step)). Step parity is a diagnostic: it is dominated by the many steps that rarely differ, such as checkouts, so it isn't used to judge progress.

## Breakdowns

### By operating system and architecture

An entry can run jobs on several operating systems, so entries can't be split by operating system directly. Instead, the **slice** of an entry for an operating system is its job units that run on that operating system. A slice's category combines its jobs' categories by the entry-level order ([Combining units](results.md#combining-units)); entry signals (trigger decision, artifacts) aren't part of any slice, because they can't be attributed to one job. A job unit present on one side only belongs to the slice of the platform its runner labels name, on the side where it exists.

For each operating system (`linux`, `macos`, `windows`), the report gives:

- the slice parity: *M* / *J* over that operating system's slices; and
- the job parity over that operating system's job units.

A job's operating system and architecture come from its runner labels (`labels` in the job object, and the same field locally), mapped with the corpus's [platform table](../../corpus/README.md#platforms). Architecture (`x64`, `arm64`) is broken down the same way, and so is each combination, such as macOS on arm64.

### By host and virtual machine

The job's platform says what GitHub would run it on; the host says what Hotstage ran it on. Every local job records three more dimensions, and each suite run is broken down by each of them, and by each combination with the job's operating system and architecture:

- **Host operating system and architecture:** the reference host the job's VM ran on, such as Linux x64 or macOS arm64.
- **x64-on-arm64 path:** for an x64 job on an arm64 host, how x64 code ran: `none` (the host's architecture matches the job's), `rosetta` (an arm64 guest in which Rosetta translates x64 user-space programs, with no x64 kernel and no `/dev/kvm`) or `emulation` (a full x64 guest, emulated).
- **VM size:** the vCPUs and RAM of the job's VM, and whether it is **GitHub-sized**: the same as GitHub's standard hosted runner for public repositories with the same label ([Measurement conditions](targets.md#measurement-conditions)). The fidelity report states the size.

These dimensions decide which results count toward a target. A job with a smaller or larger VM than GitHub's, and an x64 job on an arm64 host, is reported, but doesn't count toward any target until a later decision says otherwise. The `rosetta` path counts as fast mode, and the `emulation` path as full fidelity ([Modes](#modes)): a `rosetta` result is never pooled with full-fidelity results.

A job that needs `/dev/kvm` inside it, such as an Android emulator job, can run only on a host with nested virtualisation. On any other host, Hotstage declares the job skipped and its fidelity report says why, so the job is [unsupported](results.md#unsupported) there.

### By feature and census category

For each feature in [`features.yaml`](../../corpus/features.yaml): the entry parity and the entry-weighted job parity over the entries that list the feature. An entry counts in every feature it lists, so the groups overlap, and a mismatch counts against every feature of its entry. The breakdown shows where mismatches occur, not their cause: the mismatch's differing signals say that.

For each census category: the same, over the entries that list any feature with that category in its `census` field. This lets the results be read against the [complaint census](../research/complaint-census.md).

### Other breakdowns

Each suite run is also broken down by:

- **trigger event** (`push`, `pull_request`, `workflow_dispatch`);
- **determinism class** ([Determinism](runs.md#determinism)), with deterministic entries as their own group;
- **runner image relation** (same version on both sides, different, unknown; see [Runner images](runs.md#runner-images));
- **emulation**: units with and without emulated services; and
- **declarations**: undeclared mismatches and over-declarations ([The fidelity report's vocabulary](results.md#the-fidelity-reports-vocabulary)).

### Modes

Hotstage will have three modes: fast, full fidelity and hybrid ([charter, principle 5](../../CHARTER.md#design-principles)). Each suite run uses one mode, and rates from different modes are never pooled. An x64 job run through Rosetta on an arm64 host counts as fast mode, whatever mode the suite run uses ([By host and virtual machine](#by-host-and-virtual-machine)). A comparison of modes uses suite runs against the same baselines.

## The headline measure

**Recommendation: the entry parity rate, in full-fidelity mode, over all active entries of the current corpus,** published as "*M* of *J* workflows match GitHub (*P*%)", with its 95% interval, the counts of mismatches, local errors and unsupported entries, and the numbers of flaky, reference-error and excluded entries next to it. The entry-weighted job parity is published beside it as the **progress measure**, never as the headline.

Why entry parity:

1. **It answers the user's question.** A user runs a workflow and wants to know whether the result will be GitHub's. The charter's promise is results that match GitHub's for "their existing workflows". A workflow with one wrong output is not a workflow that matches.
2. **Every workflow counts once.** Matrices don't swamp it: at job level, one 25-leg matrix outweighs 24 single-job workflows. Trivial steps don't inflate it, as they do at step level.
3. **It can't be improved by saying less.** Unsupported entries and local errors count as not matching, and only GitHub's own inconsistency takes an entry out of the denominator.
4. **It is simple and traceable.** With about 200 entries, each is worth about half a percentage point, and every change in the number can be traced to named entries.
5. **It follows mature suites.** Kubernetes conformance accepts a product only if every required test passes, and runtime-compatibility efforts report the share of a test suite they didn't write that passes, as Deno does for Node.js's tests. A corpus entry is Hotstage's test ([Prior art](prior-art.md)).

Why full fidelity: it is the mode that promises GitHub's results; fast mode trades fidelity for speed by design, and hybrid mode depends on GitHub's service.

The price of entry parity is that it is coarse: it moves only when a whole workflow is fixed. The progress measure shows the partial progress in between, and job and step parity help find where to work. The targets, on entry parity per operating system with the progress measure beside it, are in [Parity targets](targets.md).

## Worked example

A small suite run of five entries:

| Entry | Jobs | Job categories | Entry category |
| --- | --- | --- | --- |
| A | 1 | match | match |
| B | matrix of 4 legs: 2 Linux, 2 macOS | 3 match, 1 mismatch (macOS) | mismatch |
| C | 2 | 1 match, 1 unsupported | unsupported |
| D | 2 | 2 reference error | reference error |
| E | 2 | 1 match, 1 flaky | flaky |

**Entry parity.** *M* = 1 (A); *X* = 1 (B); *U* = 1 (C); *F* = 1 (E); *R* = 1 (D). *J* = 3, so *P*(entry) = 1/3 = 33.3%, with a 95% interval of 6.1% to 79.2%. The judged share is 3/5.

**Job parity.** Matches: 1 (A) + 3 (B) + 1 (C) + 1 (E) = 6. Mismatches 1, unsupported 1; flaky 1 and reference errors 2 are left out. *J* = 8, so *P*(job) = 6/8 = 75.0% (interval 40.9% to 92.9%).

**Entry-weighted job parity.** The entries with judged jobs: A (1/1), B (3/4), C (1/2) and E (1/1: its flaky job isn't judged). (1 + 0.75 + 0.5 + 1) / 4 = 81.3%, over *n* = 4 entries.

**By operating system.** B's Linux slice has 2 matching legs: a match. Its macOS slice has a mismatch: a mismatch. If A, C and E run on Linux only, the Linux slice parity is 2/3 (A and B match; C's slice is unsupported, since its unsupported job runs on Linux; E's is flaky and left out), and the macOS slice parity is 0/1.

The rates differ widely, and each answers a different question. The headline is 33.3%: one of three judgeable workflows matched.
