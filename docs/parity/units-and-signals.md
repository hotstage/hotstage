# Units and signals

This document defines what is compared: the units of comparison, how units on the two sides are paired, and each signal, with how it is observed on GitHub and locally. How values are normalised before comparison is in [Normalisation](normalisation.md); how differences become a verdict is in [Results](results.md).

GitHub's REST API facts below were checked against GitHub's documentation on 2026-12-13, API version `2026-03-10`: [workflow runs](https://docs.github.com/en/rest/actions/workflow-runs), [workflow jobs](https://docs.github.com/en/rest/actions/workflow-jobs), [workflows](https://docs.github.com/en/rest/actions/workflows), [artifacts](https://docs.github.com/en/rest/actions/artifacts), [check runs](https://docs.github.com/en/rest/checks/runs), [workflow commands](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands), [limits](https://docs.github.com/en/actions/reference/limits) and [retention](https://docs.github.com/en/organizations/managing-organization-settings/configuring-the-retention-period-for-github-actions-artifacts-and-logs-in-your-organization). Research run R05 confirmed `2026-03-10` as the latest version on 2026-12-13. The collector pins it in every request (`X-GitHub-Api-Version: 2026-03-10`), and every baseline records the API version it was taken with: some answers differ between versions, such as the dispatch endpoint's ([workflow_dispatch](runs.md#workflow_dispatch)).

## Units of comparison

There are three levels of unit. Each comparison gives every unit at every level one [category](results.md#result-categories).

### Entry

An **entry unit** is one active corpus entry, run once for its simulated event: one workflow run on each side. It covers the entry's covered jobs and the jobs of any reusable workflows they call. Signals that belong to the run as a whole, rather than to one job, are entry signals: whether the run happened, which jobs it had, and its artifacts.

Comparisons always use a run's first attempt. Reference runs are separate workflow runs, never re-runs of one run, because a re-run shares its run's caches and artifacts ([Baselines](baselines.md#taking-a-baseline)).

### Job

A **job unit** is one job as GitHub's API lists it for the run: one per matrix leg, and one per job of a called reusable workflow. A job skipped by its condition is still a unit, with the conclusion `skipped`.

Each job unit has a **job key**, built the same way on both sides:

1. **Path.** The job's id under `jobs:` in the workflow. For a job in a called reusable workflow, the caller's job id, a slash, and the called job's id, repeated for each level of nesting: `build/test`.
2. **Matrix part.** For a job with a matrix, the job's `matrix` context as the [probe](#the-probe) reports it, serialised with the JSON Canonicalization Scheme ([RFC 8785](https://www.rfc-editor.org/rfc/rfc8785)): keys sorted, no whitespace.
3. **Fallback.** Where the probe didn't run in a job with a matrix, or might have a matrix (a job of a remote reusable workflow, a job skipped by its condition or by a failed dependency, a job that failed before its steps ran), the matrix part is `name:` followed by the job's display name, exactly as the API gives it, caller prefix included.
4. The job key is the path, or the path, one space and the matrix part.
5. **Duplicates.** If several jobs of one run have the same key, they are sorted by their normalised conclusion and then by their step sequence (as canonical JSON), and `#1`, `#2` and so on are appended in that order. Jobs that are equal in both are interchangeable, so the order between them doesn't change any verdict.

GitHub's API doesn't expose a job's matrix values: the only field that reflects them is the display name, which a workflow can change with `name:`. The probe is how both sides learn them.

| Workflow | Job keys |
| --- | --- |
| `test` with `matrix: {node: [20, 22], os: [ubuntu-latest]}` | `test {"node":20,"os":"ubuntu-latest"}`, `test {"node":22,"os":"ubuntu-latest"}` |
| `lint` with no matrix | `lint` |
| `ci` calls `./.github/workflows/build.yml`, whose job `compile` has no matrix | `ci/compile` |
| `checks` calls a remote reusable workflow whose job `style` has a matrix | `checks/style name:checks / style (ubuntu-latest)` |

**Pairing jobs.** There is one job unit for each key that occurs in any run of the comparison, reference or local. In a run where the key doesn't occur, the job's conclusion has the value `absent`, and its other signals are unobserved. A job present on one side only is therefore compared like any other: its conclusion differs, and it is a mismatch ([Comparing a signal](results.md#comparing-a-signal)).

Before that, one repair: if, in some run, a job has a fallback key that occurs in no reference run, and exactly one job of the [primary reference run](baselines.md#what-a-baseline-holds) has the same path and display name, the job takes that job's key. A local job that failed before its probe ran is then still paired with its reference counterpart.

GitHub lists a matrix job that is skipped as one job, with an unexpanded name, according to secondary reports that R05 found ([Open questions](open-questions.md), item 17); its fallback key then covers it, on both sides.

### Step

A **step unit** is one item of a job's step list, as GitHub's API lists it in the job's `steps` array: each main step, each post step (`Post Run actions/checkout@v4`), and the steps the runner adds itself. The runner's own steps (`Set up job`, `Initialize containers`, `Stop containers`, `Complete job`) are **system steps**: they are part of the job's [step sequence](#step-sequence), but they are not step units and don't count in the step-level rate. The probe's step is removed from both sides before anything is compared.

**Pairing steps.** Each job unit has an **anchor run**: the primary reference run if the job is in it, otherwise the first valid reference run that has the job, otherwise the first local run that has it. Every other run's step sequence for the job is aligned with the anchor's, as a longest common subsequence of the normalised names, computed by the standard dynamic programme. Among alignments of the same length, the one whose list of paired anchor positions is lexicographically smallest is used, and among those, the one whose list of paired positions in the other run is.

The job's step units are the anchor's steps, plus each step of another run that the alignment leaves unpaired. In a run where a step unit has no paired step, its conclusion has the value `absent`, and its other signals are unobserved. A step present on one side only is thus a mismatch.

## Signals

A **signal** is one thing that is observed on both sides and compared. Signals are of two kinds:

- **Outcome signals** decide whether a unit behaved the same: whether the run happened, which jobs ran, conclusions, and the step sequence. If an outcome signal differs between reference runs, the unit is [flaky](results.md#flaky).
- **Detail signals** are what the unit produced: outputs, annotations, artifacts, summaries, exit codes. If a detail value differs between reference runs, that value isn't compared ([unstable values](results.md#unstable-values)), and the unit is still judged on everything else.

| Signal | Unit | Kind | On GitHub | Locally |
| --- | --- | --- | --- | --- |
| [Trigger decision](#trigger-decision) | entry | outcome | REST: the run exists | Hotstage's run record |
| [Job set](#job-set) | entry | outcome | REST: list jobs for the run, with the probe for matrix values | Hotstage's job records, with the probe |
| [Job conclusion](#job-conclusion) | job | outcome | REST: job `conclusion` | Hotstage's job record |
| [Step sequence](#step-sequence) | job | outcome | REST: job `steps[].name`, by `number` | Hotstage's step records |
| [Step conclusion](#step-conclusion) | step | outcome | REST: `steps[].conclusion` | Hotstage's step records |
| [Job display name](#job-display-name) | job | detail | REST: job `name` | Hotstage's job record |
| [Step outcome](#step-outcome) | step | detail | Probe (`steps` context) | Probe |
| [Exit code](#exit-code) | step | detail | Job log | Job log |
| [Step outputs](#step-outputs) | step | detail | Probe (`steps` context) | Probe |
| [Job outputs](#job-outputs) | job or entry | detail | Probe job (`needs` context) | Probe job |
| [Annotations](#annotations) | job | detail | REST: check run annotations | Hotstage's equivalent |
| [Artifacts](#artifacts) | entry | detail | REST: list and download artifacts | Hotstage's artifact service |
| [Step summaries](#step-summaries) | step | detail | Not in REST: needs another route | The summaries the runner sends to Hotstage |

"Hotstage's run record", "job record" and so on mean the local equivalents of GitHub's run, job and check run objects. The local corpus runner must read them through an interface that returns the same fields as GitHub's REST API, so that the differ reads both sides the same way.

### Observed, unobserved and missing

For each unit, signal and run, the signal is either **observed** (the route returned a value, possibly "none") or **unobserved** (the route isn't available for this unit, or failed). Then:

| Reference runs | Local runs | Result |
| --- | --- | --- |
| observed in at least 2 valid runs | observed in every run | compared, using the values from the runs where it was observed on the reference side |
| observed in at least 2 valid runs | unobserved in at least one run | a difference: the local side must produce what the reference produced. `unobserved` counts as a local value that is never among the reference values |
| observed in fewer than 2 valid runs | anything | not compared; recorded as unobserved |

For example, the probe can't run in the jobs of a remote reusable workflow, so their step outputs are unobserved on the reference side and aren't compared. Each comparison counts its unobserved signals, so that a report can show how much was not compared.

### Trigger decision

**Definition.** Whether the simulated event creates a workflow run for the entry's workflow: `run` or `no run`.

**GitHub.** For `workflow_dispatch`, the dispatch endpoint returns the run's id (`workflow_run_id`). For `push` and `pull_request`, the collector lists the workflow's runs filtered by `event` and `head_sha` (the prepared commit) and waits up to 5 minutes for the run to appear. The collector arranges every trigger so that GitHub does create a run ([Running the comparison](runs.md#triggers)); if none appears, the reference run is [not valid](results.md#valid-reference-runs).

**Locally.** Whether Hotstage starts a run for the event, from Hotstage's run record. Hotstage decides this itself, including branch, tag and path filters; it is not told that a run is expected.

### Job set

**Definition.** The set of job keys of the run's jobs: the covered jobs and the jobs of the reusable workflows they call, without the probe job.

**GitHub.** `GET /repos/{owner}/{repo}/actions/runs/{run_id}/attempts/1/jobs`, all pages, with the matrix part of each key from the probe's output in that job's log ([The probe](#the-probe)).

**Locally.** Hotstage's job records for the run, with the probe's output in each job's log.

### Job conclusion

**Definition.** The job's conclusion when the run has completed.

**GitHub.** The job object's `conclusion`: one of `success`, `failure`, `cancelled`, `skipped`, `timed_out`, `neutral`, `action_required`. A job whose `status` isn't `completed` when the run has completed makes the reference run [not valid](results.md#valid-reference-runs).

**Locally.** The conclusion in Hotstage's job record, using the same values. Hotstage must report each value in the cases where GitHub does: for example `skipped` for a job whose `if:` is false.

**Timeouts and cancellation** (R05):

- A job that exceeds its `timeout-minutes` is **cancelled** (verified in GitHub's documentation).
- A step that exceeds its own `timeout-minutes` **fails**: to be confirmed by spike (from the runner's source on its main branch).
- `timed_out` stays a possible value, but isn't expected.
- When a run is cancelled, steps and jobs whose `if:` still evaluates to true, such as with `always()`, keep running, and the server force-ends anything still running after 5 minutes (verified). Hotstage must do the same.

**Normalisation.** None: values are compared as they are.

### Step sequence

**Definition.** The job's steps in order, as the list of their normalised names, including skipped steps, post steps and system steps, and without the probe's step. It records which steps the job had and in what order; which of them ran is in each step's conclusion (`skipped` means it didn't).

**GitHub.** The job object's `steps` array, ordered by `number`, using each step's `name`. Step numbers are sparse: post steps take numbers reserved for them, so gaps are normal and aren't compared.

**Locally.** Hotstage's step records for the job, in order. The runner names the steps, so names come from the same code on both sides.

**Normalisation.** Step names are compared after the [text rules](normalisation.md#normalisation-rules).

**Names that vary on GitHub.** A step name can contain a value that differs from run to run, such as `${{ github.run_number }}`. If every valid reference run has the same number of steps, each position whose name differs between them becomes `*` in every run's value, local runs included, before the values are compared. A difference in the number of steps between reference runs makes the signal unstable ([Comparing a signal](results.md#comparing-a-signal)).

Steps are paired between runs as described under [Step](#step).

### Step conclusion

**Definition.** The conclusion of one step: `success`, `failure`, `cancelled` or `skipped`. With `continue-on-error`, a failing step's conclusion is `success`; its [outcome](#step-outcome) is `failure`.

**GitHub.** `steps[].conclusion` in the job object.

**Locally.** The conclusion in Hotstage's step record.

### Job display name

**Definition.** The name GitHub shows for the job, after expressions in `name:` are evaluated, and with matrix values appended when the workflow doesn't set a name. It is compared because Hotstage's orchestration produces it, not the runner.

**GitHub.** The job object's `name`. For a job of a reusable workflow, GitHub prefixes the caller's name: `ci / compile`.

**Locally.** Hotstage's job record.

### Step outcome

**Definition.** For a step with an `id`, its outcome and conclusion as the `steps` context gives them to later steps: `steps.<id>.outcome` and `steps.<id>.conclusion`.

**GitHub.** Not in the REST API. The probe records the `steps` context at the end of the job.

**Locally.** The probe.

Only steps with an `id` appear in the `steps` context. That is not a gap in observation: a step without an id can't be read by any other step either.

### Exit code

**Definition.** For a step that runs a process, the exit code the runner reports when the process fails: the `N` in the runner's log line `Process completed with exit code N.`. A step without that line has no exit code (value: none). Steps that succeed have no such line.

**GitHub.** Not in the REST API. Taken from the job's log: `GET /repos/{owner}/{repo}/actions/jobs/{job_id}/logs`, which redirects to a plain-text file, split into steps at the runner's step markers. A per-step log endpoint also exists, `GET /repos/{owner}/{repo}/actions/jobs/{job_id}/steps/{step_number}/logs`, but its parameter is described as zero-based while the job object's step numbers start at 1: whether it can replace the split is to be confirmed by spike.

**Locally.** The same line in the job's log, which the same runner writes.

### Step outputs

**Definition.** For a step with an `id`, the map of its outputs as later steps see them: `steps.<id>.outputs`, after values set with `GITHUB_OUTPUT`, by an action, or by the deprecated `set-output` command.

**GitHub.** Not in the REST API. The probe records the `steps` context. Values that contain a registered secret are masked by the runner on both sides, and compared as one masked class (rule [N9](normalisation.md#n9-masked-outputs)).

**Locally.** The probe.

### Job outputs

**Definition.** The outputs of a job id as a job that needs it sees them: `needs.<job_id>.outputs`. For a matrix job, GitHub merges the legs' outputs into one map, so the outputs belong to the job id, not to a leg.

**GitHub.** Not in the REST API. The probe job, which needs every covered job, records the `needs` context ([The probe](#the-probe)).

**Locally.** The probe job.

**Masking.** The runner drops a job output that contains a masked value, with the warning `Skip output '<name>' since it may contain secret` (verified in GitHub's documentation). That it drops the whole output, not just the masked part, comes from the runner's source on its main branch: to be confirmed by spike. A dropped output and an output with `***` in it are one masked class on both sides (rule [N9](normalisation.md#n9-masked-outputs)).

**Unit.** For a job id with one job unit, the job outputs are a signal of that job. For a job id with several legs, they are an entry signal. Jobs inside called reusable workflows have no job outputs of their own here: the caller job's outputs, which the reusable workflow maps, are what the probe job sees.

### Annotations

**Definition.** The job's annotations, as a multiset of tuples: level, path, start line, end line, start column, end column, title and message. They come from workflow commands (`::error`, `::warning`, `::notice`), from problem matchers, and from the runner. Order doesn't matter. [Platform notices](normalisation.md#ignored-differences), which GitHub adds about the platform rather than the workflow, are removed before comparison.

**GitHub.** Each job is a check run (the job's `check_run_url`). `GET /repos/{owner}/{repo}/check-runs/{check_run_id}/annotations`, all pages (at most 100 a page), gives `path`, `start_line`, `end_line`, `start_column`, `end_column`, `annotation_level` (`notice`, `warning` or `failure`), `title` and `message`. GitHub keeps at most 10 warning and 10 error annotations per step; that limit applies on both sides, so it isn't normalised.

**Locally.** Hotstage's equivalent of the annotations endpoint for the job, using GitHub's levels: an `::error` command becomes `failure`.

### Artifacts

**Definition.** The artifacts the run uploaded: for each artifact, its name, and the list of files inside it, each with its path, size in bytes and SHA-256 of its content.

**GitHub.** `GET /repos/{owner}/{repo}/actions/runs/{run_id}/artifacts` lists them (`name`, `size_in_bytes`, `digest`, `expired`, `expires_at`). Each is downloaded as a zip (`GET .../artifacts/{artifact_id}/zip`, a redirect valid for one minute) and unpacked to list its files. Files are compared by the SHA-256 of each file after unzipping, never by the `digest` the API reports or the `artifact-digest` output of `actions/upload-artifact`, which cover the zip ([Normalisation](normalisation.md#ignored-differences)). Log download links also expire after 1 minute, and a public repository keeps runs, logs and artifacts for at most 90 days, so the collector archives everything a baseline holds as soon as each run finishes ([Baselines](baselines.md#what-a-baseline-holds)).

**Locally.** Hotstage's artifact service, read through the same interface, and unpacked the same way.

**Unit.** An entry signal: GitHub's API doesn't say which job uploaded an artifact.

### Step summaries

**Definition.** The Markdown a step wrote to `GITHUB_STEP_SUMMARY`, as the job summary shows it.

**GitHub.** **No route found.** Neither the REST API nor the GraphQL API reads step summaries (R05); each step's summary is limited to 1 MiB. The probe can't read them at the end of the job either: the runner deletes each step's summary file before the next step starts. A `-scrubbed` copy of the file may survive: to be confirmed by spike ([Open questions](open-questions.md), item 5). Until a spike finds a route, step summaries are unobserved on the reference side, aren't compared, and are left out of the [targets](targets.md).

**Locally.** The summary the runner uploads to Hotstage after each step.

## Recorded, not compared

These are observed for every run, but they are not signals: they don't decide a verdict. They explain verdicts, attribute changes ([Baselines](baselines.md#telling-changes-apart)) and feed the fidelity report.

| Record | On GitHub | Locally |
| --- | --- | --- |
| Runner image: operating system and image version | The `Runner Image` group in the `Set up job` section of each job's log (`Image:` and `Version:` lines) | The same group, from the local image's own description |
| Runner version | `Current runner version` in each job's log | The same line |
| Runner name | The job object's `runner_name`, such as `GitHub Actions 1000000000`. Standard hosted runners don't print `Runner name:` or `Machine name:` in the job log, as the P0-14 smoke test confirmed on Linux, Windows and macOS ([Open questions](open-questions.md), item 6) | Hotstage's job record |
| Resolved actions: each action reference and the commit SHA it resolved to | `Download action repository '<action>@<ref>' (SHA:<sha>)` lines in each job's log | The same lines |
| Resolved reusable workflows | The run object's `referenced_workflows` (`path`, `sha`, `ref`) | Hotstage's run record, same fields |
| Container images and their digests | The `Initialize containers` step's log, and Docker action steps' logs | The same logs |
| Event payload and `github.sha` | The probe job records them | The probe job |
| Network egress | Required of the collector ([Safety](runs.md#safety-requirements-for-reference-runs)) | Hotstage's own record of each VM's connections |
| Logs | The run's log archive (`GET .../runs/{run_id}/logs`) and each job's log | The same, from Hotstage |

## The probe

Some signals aren't available through GitHub's REST API: matrix values, step outcomes and outputs, job outputs and the event payload. The **probe** records them by adding to the prepared commit, identically on both sides:

1. **A probe step** at the end of every job that runs steps on a runner, in the entry's workflow and in local reusable workflows it calls:

   ```yaml
   - name: hotstage-probe
     if: always()
     continue-on-error: true
     uses: hotstage/probe@<full commit SHA>
     with:
       matrix: ${{ toJSON(matrix) }}
       strategy: ${{ toJSON(strategy) }}
       steps: ${{ toJSON(steps) }}
   ```

2. **A probe job**, `hotstage-probe`, that needs every covered job, runs `if: always()` on `ubuntu-latest`, and runs the same action with `needs: ${{ toJSON(needs) }}`, `event: ${{ toJSON(github.event) }}`, `sha: ${{ github.sha }}`, and the service URLs the workflow can read (`github.server_url`, `github.api_url`, `github.graphql_url`, and the `ACTIONS_*` URLs from the job's environment).

The probe action is a JavaScript action, owned by the project and referenced by full SHA, that writes each input to the job's log as one line, `hotstage-probe <name> <JSON>`. It writes JSON as it is, never encoded, so that the runner's secret masking applies to it as to any other log line. `continue-on-error` stops a failing probe from changing the job's conclusion, and `always()` makes it run after a failure or cancellation. The job id `hotstage-probe` must not already be used by the workflow; if it is, a numeric suffix is added.

Before comparison, the probe's step is removed from every step sequence, the probe job from the job set, and their annotations and logs from everything else. The probe still leaves traces both sides share: an extra action download in each job, an extra job in the run, and the prepared commit itself ([Running the comparison](runs.md#the-prepared-commit)). Because they are identical on both sides, they don't affect verdicts.

**What the probe can't observe.** Jobs of remote reusable workflows can't be changed, so they have no probe step: their matrix values, step outcomes and step outputs are unobserved. A job that fails before its steps run, for example in `Set up job`, runs no probe either.
