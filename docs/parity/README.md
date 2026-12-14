# Parity: how Hotstage compares a local run with GitHub

Hotstage's headline number is its parity rate: how often a workflow run locally gives the same results as the same workflow run on GitHub ([charter, principle 3](../../CHARTER.md#design-principles)). This specification defines "the same" precisely enough that two people, or two implementations of the comparison tooling, always reach the same verdict on the same pair of runs.

It is written for the people who will build the reference collector, the local corpus runner and the differ, and for anyone who reads a parity number and wants to know what it counts. The fidelity report that every Hotstage run shows its user ([principle 4](../../CHARTER.md#design-principles)) uses the same vocabulary: see the [glossary](../glossary.md).

- **Status:** version 3 of the specification, written before any of the tooling exists. Nothing here runs yet.
- **Spec version:** `parity-spec/3`. Every comparison records the spec version it was made under (see [Versions of this specification](#versions-of-this-specification)).
- **Targets:** the rates Hotstage must reach at each phase, and the conditions a measurement must meet, are in [Parity targets](targets.md), with the decisions approved on this specification.
- **Not covered here:** the tooling itself (phase 3), the layout of the fidelity report (unit P2-13), and how Hotstage presents its server URL (unit P2-18).

The words "must", "must not" and "may" state requirements on the tooling.

## Contents

| Document | What it defines |
| --- | --- |
| [Units and signals](units-and-signals.md) | What is compared: entries, jobs and matrix legs, steps; each signal, how it is observed on GitHub and locally, and the probe that observes what GitHub's API doesn't expose |
| [Normalisation](normalisation.md) | The differences that are ignored and why, the differences that are never ignored, and the normalisation rules, with worked examples |
| [Results](results.md) | The result categories, how a comparison reaches one, flakiness, and how the categories connect to the fidelity report |
| [The parity rate](parity-rate.md) | The formulas at entry, job and step level, matrix weighting, breakdowns by operating system and feature, and the recommended headline measure |
| [Running the comparison](runs.md) | Preparing a run, simulating triggers on both sides, moving references, runner images, determinism classes, and the safety requirements for reference runs |
| [Parity targets](targets.md) | The targets per phase and for 1.0, how they are measured, the reference hosts and VM sizes they are measured on, the corpus subsets they apply to, and the decisions approved on this specification |
| [Baselines](baselines.md) | How reference results are stored, refreshed and versioned, and how a corpus change, a GitHub change and a Hotstage regression are told apart |
| [Prior art](prior-art.md) | What this specification takes from web-platform-tests, test262, Kubernetes conformance, Bun, Deno and Wine |
| [Open questions](open-questions.md) | What the reference collector (P3-03) must verify against real GitHub behaviour, and questions for an empirical research run |

## The comparison in one page

For each active entry of the [conformance corpus](../../corpus/README.md):

1. **Prepare.** The reference collector copies the entry's repository, at its pinned commit, into the reference organisation, and makes a *prepared commit* on top of it: the entry's workflow with only the covered jobs, plus the probe. Both sides run exactly this commit ([Running the comparison](runs.md#the-prepared-commit)).
2. **Run on GitHub.** The collector triggers the entry's event three times, as three separate workflow runs, one after another. These three *reference runs* form the entry's *baseline*. Every action reference, reusable workflow and container image each run resolves is recorded as a commit SHA or image digest ([Baselines](baselines.md)).
3. **Run locally.** The local corpus runner runs the same prepared commit, for the same event, with every reference pinned to what the reference runs resolved ([Moving references](runs.md#moving-references)).
4. **Observe.** Both sides are observed the same way: GitHub's REST API on the reference side and Hotstage's equivalent locally, the job logs on both sides, and the probe's output in those logs ([Units and signals](units-and-signals.md)).
5. **Normalise.** Values that are expected to differ, such as run ids, service URLs, temporary names and log timestamps, are rewritten to placeholders on both sides ([Normalisation](normalisation.md)).
6. **Compare and classify.** Each step, job and entry gets one category: match, mismatch, local error, reference error, flaky, unsupported or excluded ([Results](results.md)).
7. **Aggregate.** The categories are counted into parity rates, overall and by operating system, architecture, feature, host and mode ([The parity rate](parity-rate.md)), and compared with the [targets](targets.md).

## Principles

The rules in the other documents follow from these. Where a case isn't covered, decide it by them, and then add the rule.

1. **Compare what a user would notice.** A signal is compared if a user, or a later step or job, could see it differ: a conclusion, an output, an annotation, an artifact. Values that only describe the run, such as ids and timings, are not compared.
2. **Observe both sides the same way.** Wherever a signal can be observed through the same route on both sides (the job log, the probe), that route is used on both sides, even where Hotstage could observe it more directly. A difference in how a value is observed must never look like a difference in behaviour.
3. **Give both sides the same identity.** Everything a workflow can see that Hotstage can make identical must be identical: the repository's owner and name, the commit, the ref, the event, the inputs, the actor, the resolved action SHAs. Only what can't be made identical is normalised: ids the service assigns, URLs of the services, machine names, generated temporary names.
4. **Normalisation may hide a difference, but never create one.** Every rule is applied to both sides alike. A rule that would make two different values equal must say why that difference doesn't matter.
5. **Judge only what GitHub does consistently.** A value that differs between reference runs isn't held against Hotstage. Where the outcome of a job differs between reference runs and every local outcome is one GitHub also gave, the job is flaky and is left out of the rate; where only a detail differs, that detail isn't compared.
6. **Admitting a gap doesn't improve the score.** A unit Hotstage says it can't run, and a unit where Hotstage itself fails, count against the parity rate exactly as a mismatch does. They are reported separately so that readers can see why.
7. **Every verdict can be explained.** A comparison records which signals differed, with both normalised values, and keeps the raw observations so that it can be re-run under a later version of the rules.

## Versions of this specification

The specification has a version, `parity-spec/N`. Every comparison and every published rate records the version it was made under.

- A change that can change a verdict needs a new version: a new or removed signal, a change to a normalisation rule, a category or a formula. The pull request that makes it updates these documents and says what changes.
- Clarifications that change no verdict, and new entries in the maintained lists (platform notices, infrastructure markers; see [Results](results.md#maintained-lists)), don't. The lists carry their own dates.
- Rates computed under different versions aren't compared directly. Because the raw observations are kept ([Baselines](baselines.md#what-a-baseline-holds)), the differ can re-run the comparison of an older suite run under the new version, and a report that compares two suite runs must do so.

| Version | Change |
| --- | --- |
| `parity-spec/1` | The first version (unit P0-12) |
| `parity-spec/2` | Service URLs become placeholders on both sides (rule [N8](normalisation.md#n8-service-urls)), replacing the rewrite of Hotstage's URLs to GitHub's in N5; breakdowns by host, x64-on-arm64 path and VM size; jobs that need `/dev/kvm` unsupported on hosts without nested virtualisation; reference repositories are forks; masked outputs and dropped outputs are one class (rule [N9](normalisation.md#n9-masked-outputs)); corrections from research run R05 (path filter limits, runner names from the job object, the pinned API version, step summaries, timeouts and cancellation, artifact digests); the flakiness rule made provisional; run volume added (unit P0-13) |
| `parity-spec/3` | A suite run is local only, and reference runs happen in release and weekly reference cycles ([Reference cycles](runs.md#reference-cycles)); volatile entries are judged only in suite runs with same-day reference runs, and are otherwise **no fresh baseline**, a new category left out of the rate ([Results](results.md#no-fresh-baseline)); extension runs wait for the next cycle; a weekly sentinel run keeps a baseline older than 30 days current; run volume recomputed for that schedule; the dispatch response and the missing runner and machine name lines confirmed by the smoke test (unit P0-14) |
