# Baselines

A **baseline** is the set of reference runs that an entry's local runs are compared with. This document defines what a baseline holds, how it is taken, stored and refreshed, and how a change in an entry's result is attributed to the corpus, to GitHub or to Hotstage.

## What a baseline holds

A baseline is identified by the entry id and the start time of its first reference run, in UTC: `brianc--node-postgres--ci/2026-12-20T03:14:07Z`. It holds:

**What it was taken from.**

- The entry: the git blob SHA of the entry file, the corpus commit, and the **run key**, a SHA-256 of the fields that affect a run (`source`, `workflow`, `jobs`, `trigger`, `requirements.secrets` and `requirements.variables`), serialised with the JSON Canonicalization Scheme.
- The commits: the pinned commit *P*, the prepared commit *P′*, the base commit *B*, and for pull requests each run's merge commit as a raw commit object ([Triggers](runs.md#triggers)).
- The versions of the tools and services: the spec version, the GitHub REST API version the collector pinned (`2026-03-10` today; see [Units and signals](units-and-signals.md)), the probe, the collector, and the revision of the [maintained lists](results.md#maintained-lists).

**For every reference run**, valid or not:

- the run's id, trigger time, validity, and the reason if it isn't valid;
- the raw observations: the run object, the job objects, every job's annotations, the artifact manifests (each artifact's name and files, with sizes and SHA-256), the logs, and the probe's output;
- the records: resolved references, runner image and runner versions, and the egress record ([Recorded, not compared](units-and-signals.md#recorded-not-compared)); and
- the normalised observations, which can always be recomputed from the raw ones.

**The primary reference run** is the baseline's first valid run. The local run takes its run number, pull request number and merge commit from it ([Identity](runs.md#identity)).

Raw observations are kept so that a comparison can be repeated under a later spec version without running anything again. GitHub's log download links expire after 1 minute, and a public repository keeps runs, logs and artifacts for at most 90 days, so the collector archives everything a baseline holds as soon as each run finishes, not later.

## Where baselines are stored

Baselines are open conformance data ([charter, principle 6](../../CHARTER.md#design-principles)). The storage below is approved ([Decisions](targets.md#decisions)), subject to a licence check per source repository before anything is published, logs of third-party workflows included ([Open questions](open-questions.md#for-the-reference-collector-p3-03-to-verify)). The layout, for the tooling units to confirm:

- **Results** (manifests, normalised observations and comparison results) as JSON, in a public data repository separate from this one, one folder per entry and one file per baseline. Baselines change often and are large in total, so they would swamp this repository's history.
- **Logs and artifact archives** in an object store, linked from the manifests. Cloudflare R2 is proposed; the tooling units choose and set it up.
- **A yearly snapshot** of the data repository and the archives, deposited with a DOI on Zenodo, so that published rates can be cited and checked after the live data has moved on.
- **Append-only.** Nothing recorded in a baseline is ever changed or removed. The only addition allowed is more reference runs, taken to settle a comparison ([The procedure](results.md#the-procedure), step 6); later comparisons use all its valid runs. A new baseline supersedes an old one, and every comparison names the baseline and the runs it used, so old results can always be traced.

The file formats are for P3-03. This specification defines what they must contain, not how.

## Taking a baseline

1. The collector prepares the repository and *P′* ([Running the comparison](runs.md)).
2. It triggers the entry's event, waits for the run to complete, and reads everything the baseline holds. It repeats this, one run after another, until it has **3 valid runs**, or has made 5 attempts. Fewer than 2 valid runs is a [reference error](results.md#reference-error).
3. It checks that the valid runs resolved every reference to the same SHA or digest. If not, it discards the baseline and starts again, once.
4. It runs the safety checks ([Safety](runs.md#safety-requirements-for-reference-runs)) and publishes the baseline.

Each run is a new workflow run, with an empty cache. Within a baseline, every run uses the same *P′* and *B*; each pull request run opens its own pull request, so their numbers and merge commits differ. The merge commit, and the number where it appears in a ref or a pull request URL, are normalised ([N5](normalisation.md#n5-run-identity)); other values that contain them differ between reference runs, and are left to stability masking. If [comparing](results.md#the-procedure) needs more reference runs, up to 6 valid runs in all, they are added to the same baseline.

**Why three runs.** One run can't show that GitHub is inconsistent; two can show it but can't tell which outcome is usual; three can, at three times the cost of one. Ten repeats, as web-platform-tests uses to check a new test's stability, would cost too much for 200 entries with up to 30 jobs each. Three runs miss rare flakiness: an outcome that occurs in 10% of runs shows up in three runs only 27% of the time. The procedure makes up for that where it matters: when a local result differs, the entry is run locally twice more and, if either side varies, three more reference runs are taken ([The procedure](results.md#the-procedure)).

**The rule is provisional.** Three reference runs, with confirmation and extension runs on a difference, is the starting rule. It will be recalibrated by the empirical pilot that R05 designs, before the corpus runs at scale, with this stop rule: **if any stratum of the pilot shows more than 20% disagreement between GitHub's runs, entries in that stratum move to 5 reference runs.** The reason: for a signal that flips with probability *p* in each run, *k* runs show any disagreement with probability 1 − *p*^*k* − (1 − *p*)^*k*. For *p* = 0.10 that is 0.27 with 3 runs and 0.41 with 5; for *p* = 0.30, 0.63 and 0.83. Where GitHub disagrees with itself often, 3 runs miss too much of it ([Open questions](open-questions.md#for-research-run-r05)).

## Refreshing a baseline

A baseline is **current** until one of these happens; the entry then needs a new baseline before it is compared again.

| Trigger | Why |
| --- | --- |
| The entry's run key changes | The entry now describes a different run. Changes to other fields, such as `status`, `features`, `licence` or `provenance`, don't affect the run |
| The entry is volatile (`time-dependent` or `external-content`) | Its results change with time, so it gets a fresh baseline in every release and weekly cycle, and is judged only in those cycles' suite runs ([Determinism](runs.md#determinism)) |
| A release cycle | Every baseline is retaken in each release cycle ([Reference cycles](runs.md#reference-cycles)), so a release is judged against today's GitHub |
| The baseline is 30 days old, and a sentinel run differs from it | GitHub updates its runner images, its runner and its services continually. Each weekly cycle compares one sentinel run of every deterministic entry with its baseline, as a comparison with the baseline in the reference's place and the sentinel run in the local side's. A baseline older than 30 days stays current only while its sentinel runs agree with it; once one differs, the entry gets a new baseline in the next cycle. A month is well within the 90 days before GitHub deletes logs and artifacts |
| A label an entry uses moves or is retired (such as `ubuntu-latest` moving to a new release) | The jobs now run on a different image |
| A new spec version changes what is collected (a new signal, a new probe) | The old baseline lacks the new observations. A version that only changes comparison rules needs no refresh: the stored observations are compared again |

The 30-day interval is approved as a starting point ([Decisions](targets.md#decisions)). With one release about every 30 days, which the [run volume](runs.md#reference-run-volume) assumes, the release cycle refreshes most baselines before they reach it. It may change, by pull request, once the empirical pilot that R05 designs gives data on how quickly baselines go stale.

## Telling changes apart

Every comparison records four things that can change between two suite runs: the **entry** (its run key), the **baseline** (its id), the **Hotstage version**, and the **spec version**, besides the mode. When an entry's category changes between suite runs A and B, the change is attributed as follows:

1. **Spec.** If the spec versions differ, compare A's stored observations again under B's version first, then continue with the result.
2. **Corpus.** If the run key changed, it is a **corpus change**. The new baseline that a new run key requires doesn't count as a second change.
3. **GitHub.** Otherwise, if the baseline changed, compare the two baselines with each other, using the differ with the old baseline in the reference's place and the new one in the local side's. If they differ, it is a **GitHub-side change**, recorded with what changed:
   - resolved references (an action or reusable workflow moved upstream: expected for `moving-refs` entries);
   - the runner image or runner version; or
   - neither: GitHub's service behaves differently.
4. **Hotstage.** Otherwise, if the Hotstage version changed, it is a **Hotstage change**: a **regression** if the entry left `match`, an **improvement** if it reached it.
5. **Noise.** If nothing changed, the entry behaves inconsistently on one side, and should be examined as possibly flaky.

For a **volatile** entry the baseline changes in every suite run that judges it, so step 3 is skipped for it: if the Hotstage version changed, go to step 4; if not, the change is attributed to GitHub or the external content, without more detail.

If more than one of entry, baseline and Hotstage changed between A and B, other than as allowed above, the attribution is **confounded**. The tooling then separates the causes by running the older Hotstage against the new baseline (or, for a deterministic entry whose old baseline is still current, the new Hotstage against the old baseline).

To keep attribution simple, suite runs that judge a Hotstage change reuse current baselines, and baseline refreshes run against an unchanged Hotstage version, so that each suite run changes one thing at a time. A release cycle changes both at once: it retakes every baseline for a new release. Its attribution separates them by also running the previous release against the new baselines, locally, which needs no reference runs. Comparing each new baseline with the one it replaces is also the charter's **drift detection** ([hard limits](../../CHARTER.md#hard-limits)): it shows when GitHub's behaviour changes, before it shows up as a fall in parity.
