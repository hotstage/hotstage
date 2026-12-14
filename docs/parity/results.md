# Results

This document defines the categories a comparison can give a unit, the procedure that assigns them, how flakiness is told apart from a mismatch, and how the categories connect to the fidelity report. The units and signals are defined in [Units and signals](units-and-signals.md), and the values compared are normalised first ([Normalisation](normalisation.md)).

## Result categories

Every entry, job and step unit gets exactly one category.

| Category | Meaning | In the parity rate |
| --- | --- | --- |
| **match** | Every compared signal agrees with the reference | Numerator and denominator |
| **mismatch** | At least one compared signal differs from a value the reference produced consistently, and the difference is confirmed | Denominator only |
| **local error** | The local side failed to produce a complete result for reasons other than the workflow's own behaviour: Hotstage, its virtual machine or the local corpus runner failed | Denominator only |
| **unsupported** | Hotstage declared, in the run's fidelity report, that it skipped the unit because it can't run it | Denominator only |
| **flaky** | GitHub itself doesn't give a consistent outcome for the unit, and every local result is one GitHub also gave | Neither |
| **reference error** | GitHub didn't produce a usable baseline: too few valid reference runs, or a baseline that contradicts itself | Neither |
| **excluded** | The entry is quarantined or retired, so it wasn't run | Neither |
| **no fresh baseline** | The entry is volatile, and the suite run has no reference runs from the same day to judge it by | Neither |

The categories that count in the denominator are the ones a user would experience as "Hotstage didn't give GitHub's result". Reference errors, flaky units, excluded entries and entries with no fresh baseline say nothing about Hotstage, so they are left out, and always reported next to the rate. The formulas are in [The parity rate](parity-rate.md).

### Match

Every signal that was compared agrees ([Comparing a signal](#comparing-a-signal)). A unit with no compared signals at all, because every signal was unobserved on the reference side, can't happen at job or entry level: conclusions are always observed for a valid reference run.

### Mismatch

At least one signal differs, after the confirmation runs ([The procedure](#the-procedure)). Every mismatch records the signals that differ, with the normalised values from each side, so that a reader can see why.

### Local error

The local side failed for reasons of its own:

1. Hotstage reported an internal error for the run or the job, in its own records.
2. A job's virtual machine failed to start, its runner failed to connect, or Hotstage lost contact with it, as Hotstage's records show or as a [local infrastructure marker](#maintained-lists) in the job's log shows.
3. The local run didn't complete within the entry's [run time limit](#the-run-time-limit).
4. The local corpus runner failed. It retries once before giving this result, and records the failure as its own, so that reports can tell it from a Hotstage failure.

A job that needs, directly or through other jobs, a job with a local error is a local error too: its inputs are missing. Local errors count against Hotstage because a user would see a failure, whatever its cause.

### Unsupported

Hotstage declares, in the fidelity report of the local run itself, that it skipped a unit because it can't run it: for example, a macOS job when no Mac is available, a job that needs `/dev/kvm` on a host without nested virtualisation, or a feature Hotstage doesn't have yet. The declaration must be made during the run. The local corpus runner reads it and must not add to it, and nothing decided after the comparison can make a unit unsupported.

- A step declared skipped is unsupported, and so is the job that contains it: its other signals would be affected.
- A job declared skipped is unsupported, and so are its steps, and every job that needs it.
- An entry that Hotstage refuses to run is unsupported, with all its jobs and steps.

Unsupported units count against the rate (principle 6 in the [overview](README.md#principles)): saying "I can't" must never score better than trying and failing. They are reported separately, because they show work still to do rather than work done wrong.

### Flaky

GitHub gives different outcomes for the unit across the reference runs, and the local results are all among them ([Comparing a signal](#comparing-a-signal)). Neither side can be judged, so the unit is left out of the rate. A unit whose local results vary while GitHub's don't is not flaky: that is a mismatch, because the instability is Hotstage's.

### Reference error

The baseline can't be trusted:

1. Fewer than 2 [valid reference runs](#valid-reference-runs) after 5 attempts.
2. The valid reference runs resolved action references or reusable workflows to different SHAs, twice in a row ([Taking a baseline](baselines.md#taking-a-baseline)).
3. The collector can't run the entry as it stands: a covered job needs a job that isn't covered, or no base commit lets the trigger through ([Running the comparison](runs.md)).

A reference error makes the whole entry, and all its units, reference errors. It is retried in the next [reference cycle](runs.md#reference-cycles), because a new baseline needs reference runs.

### Excluded

The entry's `status.state` was `quarantined` or `retired` when the suite run started ([corpus README](../../corpus/README.md#status)). The entry isn't run on either side and has no job or step units. Quarantine is the corpus's existing mechanism; this specification only says when to propose it ([Flaky entries over time](#flaky-entries-over-time)).

### No fresh baseline

The entry is volatile (`time-dependent` or `external-content`), and the suite run isn't part of a release or weekly [reference cycle](runs.md#reference-cycles), so there are no reference runs from the same day to compare it with ([Determinism](runs.md#determinism)). An older baseline would judge Hotstage against a past day's dates or content, so the entry isn't compared, and has no job or step units in the rate. The local corpus runner may still run it, to show local errors, but gives it no verdict. Each suite run reports how many entries had no fresh baseline, and which.

## Valid reference runs

A reference run is **valid** unless one of these holds:

1. **No run.** No workflow run appeared within 5 minutes of the trigger.
2. **Didn't finish.** The run didn't complete within the entry's [run time limit](#the-run-time-limit), or the collector had to cancel it.
3. **Didn't start.** The run's conclusion is `startup_failure`. Corpus workflows start on GitHub upstream, so this points to the collector's preparation, not to the workflow.
4. **Infrastructure failure.** A job's log contains a [reference infrastructure marker](#maintained-lists), such as `The hosted runner lost communication with the server`.
5. **Unreadable.** The collector couldn't read the run's job list or job objects after retries. (If another route fails, such as one job's annotations, only those signals are unobserved for that run.)
6. **Safety incident.** The run had a job that is neither covered, nor a job of a reusable workflow a covered job calls, nor the probe job, or the audit after the run found a change outside the run ([Safety](runs.md#safety-requirements-for-reference-runs)). The collector also proposes quarantining the entry.

The collector keeps taking reference runs until it has 3 valid ones, or has made 5 attempts.

### The run time limit

An entry's **run time limit** is the longer of 7 hours and twice the longest valid reference run of the entry so far, measured from the trigger to the run's completion. Seven hours is GitHub's limit for one job, 6 hours, plus an hour; a run whose jobs run one after another can legitimately take longer, which the second term allows. The same limit applies to reference runs, to the collector's cancellation ([Safety](runs.md#safety-requirements-for-reference-runs)) and to local runs.

## Comparing a signal

For one unit and one signal:

- **R** is the set of the signal's normalised values in the valid reference runs where it was observed. If it was observed in fewer than 2 valid reference runs, the signal isn't compared ([Observed, unobserved and missing](units-and-signals.md#observed-unobserved-and-missing)).
- **L** is the set of its values in the local runs: one per local run, with `unobserved` for a run where it wasn't observed. `unobserved` is never in R.
- A unit missing from a run is not unobserved: its conclusion has the value `absent` in that run ([Pairing jobs](units-and-signals.md#job)).

| Case | Outcome signal | Detail signal |
| --- | --- | --- |
| R is empty (unobserved on GitHub) | not compared | not compared |
| R has one value, and L is that value | agrees | agrees |
| R has one value, and L is anything else, or the signal is unobserved locally | differs | differs |
| R has several values, and L is a subset of R | unstable | masked: not compared |
| R has several values, and L has a value outside R | differs | masked: not compared |

For detail signals made of parts (annotations, step summaries, artifacts, and outputs by key), "masked" applies to each part, by the rules below, not to the signal as a whole.

A unit's category, among match, mismatch and flaky, follows from its signals: **mismatch** if any signal differs, otherwise **flaky** if any outcome signal is unstable, otherwise **match**.

### Unstable values

A detail value that differs between reference runs is **masked**: it isn't compared, and the comparison counts it. Masking is as fine-grained as the signal allows, so that one varying value doesn't hide the rest:

| Signal | What is masked |
| --- | --- |
| Step outputs, job outputs | Each output by key. The set of keys is compared as one value |
| Exit code, step outcome, job display name | The value |
| Annotations | Each annotation, as below |
| Step summaries | Each line, as below |
| Artifacts | Each part, as below |

**Annotations.** Let *stable* be the annotations present in every valid reference run (the multiset intersection) and *possible* those present in any (the multiset union). The local annotations agree if they include every stable annotation and nothing outside the possible ones.

**Step summaries.** If every reference run's summary has the same number of lines, each line that is the same in all of them is compared with the same line locally, and the local summary must have that number of lines. If the number of lines varies, the whole summary is masked.

### Artifacts under stability masking

1. **Names.** Every artifact name present in all valid reference runs must be present locally; a local name present in no reference run differs.
2. **File lists.** For each artifact present in all reference runs: if its set of file paths is the same in every reference run, the local set must equal it. If the set varies, only the number of files is compared, if that is stable.
3. **Files.** For each file present in every reference run and locally: the SHA-256 is compared if it is the same in every reference run; otherwise the size is compared if that is the same; otherwise nothing.

## The procedure

For each entry, the local corpus runner and the differ:

1. **Exclusion.** If the entry is quarantined or retired, it is excluded. Stop. If it is volatile and the suite run has no same-day reference runs, it has no fresh baseline. Stop.
2. **Baseline.** Use the entry's baseline: at least 2 and usually 3 valid reference runs ([Baselines](baselines.md)). If there is none, take one, in a reference cycle; in any other suite run, the entry is a reference error until the next cycle takes one. If taking it fails, the entry is a reference error. Stop.
3. **First local run.** Run the entry locally once.
4. **Classify.** A unit with a local error in any local run so far is a local error. Otherwise, a unit declared skipped in any local run's fidelity report is unsupported. Compare every other unit, as above. Repeat this step after every new run.
5. **Confirm.** If any unit is a mismatch, run the entry locally twice more, and compare again with all three local runs. A difference seen once is not enough: it may have been a rare outcome on either side.
6. **Extend.** If a unit is still a mismatch, and for one of its differing signals either L or R has more than one value, take up to 3 more valid reference runs, in at most 5 attempts, and compare again with all of them. This settles whether GitHub also gives the local value sometimes. Extension runs are taken only in a [reference cycle](runs.md#reference-cycles): in any other suite run, the entry keeps its result from step 5, and the runs are taken in the next cycle. The new runs must resolve every reference to the SHAs and digests the baseline recorded; if one doesn't, it isn't used, and the entry keeps the result from step 5. The runs are added to the baseline ([Baselines](baselines.md#what-a-baseline-holds)).
7. **Record** each unit's category, the signals that differ or are unstable, the masked values, and the unobserved signals.

At most 3 local runs and 6 valid reference runs are used for one entry in one suite run.

**Volatile entries.** For an entry that is `time-dependent` or `external-content` ([Determinism](runs.md#determinism)), in a suite run of a release or weekly cycle, the baseline is taken in the suite run itself, and the runs are interleaved: reference run 1; local run 1; reference runs 2 and 3; then any confirmation runs, and any extension runs. Every run of the entry in the suite run must start on the same UTC day. If the baseline has to be taken again (its runs resolved references differently), the local runs made against it are discarded and repeated. If the runs can't all start on one UTC day, the comparison is discarded, the entry is a reference error for this suite run, and it is tried again in the next cycle.

### Combining units

A job's category comes from its own signals and from its steps; an entry's from its own signals and its jobs. Where several apply, the first in this order wins:

1. excluded
2. no fresh baseline
3. reference error
4. local error
5. unsupported (at job level: if the job or one of its steps was declared skipped)
6. mismatch
7. flaky
8. match

At **entry level** the order differs in one place: **mismatch comes before unsupported**. An entry with one mismatched job and one unsupported job is a mismatch, because it is known to be wrong, not just incomplete. At job level, an unsupported job isn't compared at all, so it can't also be a mismatch.

Steps take their own category only when their job is a match or a mismatch. Otherwise, every step of the job takes the job's category: the steps of an unsupported job are unsupported, those of a flaky job are flaky, and so on.

## The fidelity report's vocabulary

Every Hotstage run reports what was **emulated**, what was **skipped** and what was **different** from GitHub ([charter, principle 4](../../CHARTER.md#design-principles)). The layout of that report is for P2-13; its terms connect to the result categories as follows.

| Fidelity report says | Meaning | In a comparison |
| --- | --- | --- |
| **emulated** | Hotstage provided its own stand-in for a GitHub service: the artifact or cache service, the API, the token, the OIDC issuer | Compared normally. The unit records what was emulated, so that rates can be split by emulation |
| **skipped** | Hotstage didn't run something that GitHub would have | **unsupported** |
| **different** | Hotstage ran it, but says the result may differ from GitHub's, for example because its runner image is a different version | Compared normally, and recorded as a **declared difference** |

Two cross-checks keep the fidelity report honest, and every suite run reports them:

- **Undeclared mismatches:** mismatched units that the fidelity report didn't mark as emulated or different. These are the worst kind of gap, because a user would get no warning. The target is none.
- **Over-declarations:** units with a declared difference that matched in every comparison of the suite run. They suggest the report warns about something that isn't a problem. (Wine counts a test that passes when it is marked as expected to fail, `todo_wine`, as a failure, for the same reason; see [Prior art](prior-art.md).)

## Flaky entries over time

An entry with a flaky unit in 3 consecutive suite runs is proposed for quarantine: the tooling opens an issue that shows the varying values. A maintainer decides, and records the decision in the entry's `status`. Flaky units are never quietly dropped: each suite run reports how many units were flaky, and which.

## Maintained lists

Three lists support the rules above. Each item has an id, a regular expression, the reason, and the date it was added. Adding or changing an item doesn't change the spec version, but every comparison records the revision of the lists it used.

| List | Matched against | Effect |
| --- | --- | --- |
| Platform notices | Annotation messages, after normalisation | The annotation is removed on both sides ([Normalisation](normalisation.md#ignored-differences)) |
| Reference infrastructure markers | Reference job logs | The reference run is not valid |
| Local infrastructure markers | Local job logs | The job is a local error |

The lists will live with the tooling that uses them; P3-03 starts them.

## Worked examples

**A clean match.** `brianc--node-postgres--ci`: three valid reference runs, every job `success`, the same step sequences, outputs and annotations. The local run agrees on everything. Every unit is a **match**; no confirmation runs are needed.

**GitHub is flaky; Hotstage matches one outcome.** A test job's conclusion is `success`, `failure`, `success` in the three reference runs: R = {success, failure}. The local run gives `success`. L is a subset of R and the conclusion is an outcome signal, so the job is **flaky**, and left out of the rate. Had Hotstage given `cancelled`, the signal would differ; three local runs giving `cancelled` each time, and three more reference runs with no `cancelled`, make it a **mismatch**.

**Hotstage is flaky; GitHub isn't.** The reference runs all give `success`. The first local run gives `failure`, so the entry is run twice more: `success`, `success`. L = {failure, success} differs from R = {success}, and L has more than one value, so three more reference runs are taken: all `success`. The job is a **mismatch**: the instability is Hotstage's.

**A tool version differs.** A step writes `go version` to an output. Every reference run gives `go1.25.5 linux/amd64`; every local run gives `go1.25.4 linux/amd64`, because the local image is one release older. The output differs, and the values are stable on each side: a **mismatch**, recorded with both image versions ([Runner images](runs.md#runner-images)). If the fidelity report had declared the image difference, it is a declared difference; if not, an undeclared mismatch.

**Hotstage can't run a job.** An entry has a Linux job and a macOS job, and the machine has no Mac. The fidelity report says the macOS job was skipped. The Linux job matches. At job level: one match, one **unsupported**. At entry level: **unsupported**.

**GitHub has an outage.** In reference run 2, a job's log ends with `The hosted runner lost communication with the server`. Run 2 isn't valid; the collector takes a fourth run, which is valid. The baseline has 3 valid runs, and run 2 is kept for the record only.

**A quarantined entry.** An entry has `status.state: quarantined`. It isn't run, and is **excluded**. It appears in the report's count of excluded entries, and nowhere else.
