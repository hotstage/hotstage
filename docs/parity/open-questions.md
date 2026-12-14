# Open questions

This specification was written before any of the tooling exists, from GitHub's documentation and the corpus. Some of what it relies on must be checked against real GitHub behaviour before the tooling depends on it, and some of its choices should be checked against data. This document lists both.

## For the reference collector (P3-03) to verify

Each item names the assumption, where the specification relies on it, what to do if it turns out to be wrong, and its status after the desk research of research run R05 (checked on 2026-12-13): **answered**, **partly answered**, or **needs a spike**, a small run on GitHub that checks one assumption.

| # | Assumption to verify | Relied on in | If it is wrong | Status |
| --- | --- | --- | --- | --- |
| 1 | Events that happen while Actions is turned off for a repository don't start runs when Actions is turned on again | [Triggers](runs.md#triggers) | Find another quiet setup, such as setting up refs in a fresh repository before its workflow files exist | Needs a spike |
| 2 | For a push whose `before` is the base commit *B*, path filters are evaluated on the two-dot diff *B*..*P′*; for a pull request, on the three-dot diff. R05 found the limit is 3,000 changed files on github.com, not 300, and that a push of more than 1,000 commits, a diff that times out, or a tag push isn't filtered ([Choosing the base commit](runs.md#choosing-the-base-commit)); the diff forms are still to verify | [Choosing the base commit](runs.md#choosing-the-base-commit) | Change how *B* is chosen | Partly answered: the file limit is 3,000, not 300 |
| 3 | Which conclusion GitHub gives a job, and its steps, when the job exceeds `timeout-minutes`, and the same for a step's own `timeout-minutes`. R05: a job is `cancelled` (verified); a step fails (runner source, to be confirmed by spike); `timed_out` isn't expected | [Job conclusion](units-and-signals.md#job-conclusion) | Hotstage reproduces whatever GitHub does; the specification needs no change | Partly answered: a job is cancelled; a step's timeout is to be confirmed |
| 4 | The probe step runs, with `if: always()`, after a failure, a cancellation and a job timeout; `continue-on-error` keeps its failure out of the job's conclusion; the runner masks secrets in its output; the JavaScript probe runs on every standard runner and in container jobs, Alpine included; and its log lines aren't truncated | [The probe](units-and-signals.md#the-probe) | Signals the probe can't observe in a case become unobserved in that case | Partly answered |
| 5 | A route to step summaries. R05: no REST or GraphQL route exists, and the runner deletes each step's summary file before the next step starts; a `-scrubbed` copy may survive, to be confirmed by spike | [Step summaries](units-and-signals.md#step-summaries) | Step summaries stay unobserved, aren't compared, and stay out of the targets | Partly answered: no API route; a spike must look for the `-scrubbed` file |
| 6 | The job log endpoint's text can be split into steps reliably, and it contains `Process completed with exit code N.`, the `Runner Image` group, `Current runner version`, and a `Download action repository ... (SHA:...)` line for every action, nested composite actions included. R05: standard hosted runners don't print `Runner name:` or `Machine name:` (runner source, to be confirmed by spike), so runner names come from the job object; step numbers are sparse, and a per-step log endpoint exists whose numbering needs a spike | [Units and signals](units-and-signals.md), [Moving references](runs.md#moving-references) | Use the run's log archive or the per-step endpoint instead, or record what is missing with the probe | Partly answered: the runner and machine name lines are wrong |
| 7 | Container image digests appear in the logs of `Initialize containers` and of Docker action steps | [Moving references](runs.md#moving-references) | Record digests with the probe, for example from `docker image ls --digests` | Needs a spike |
| 8 | `referenced_workflows` lists nested reusable workflows, with the SHA each resolved to | [Moving references](runs.md#moving-references) | Read the SHAs from the logs or the probe | Partly answered |
| 9 | The annotations API reports `::error` as `failure`; what `path` an annotation without a file gets; and which annotations GitHub adds about the platform, to start the platform notice list | [Annotations](units-and-signals.md#annotations), [Maintained lists](results.md#maintained-lists) | Adjust the level mapping and the list | Partly answered |
| 10 | The step names in the job object aren't truncated or changed by GitHub, and the job `name` of a reusable workflow's job is `<caller name> / <called name>` | [Step sequence](units-and-signals.md#step-sequence), [Job display name](units-and-signals.md#job-display-name) | Normalise what GitHub changes, on both sides | Partly answered |
| 11 | Deleting a repository's caches through the API makes them unavailable to the next run at once | [Caches and state](runs.md#caches-and-state) | Wait, or use a fresh repository per run | Needs a spike |
| 12 | A push or pull request run can be found by listing runs with `head_sha` *P′* and the event; for a pull request, the run's `head_sha` is the head commit and `github.sha` the merge commit | [Trigger decision](units-and-signals.md#trigger-decision) | Find runs another way | Partly answered |
| 13 | A pull request whose base is an ancestor of its head gets a merge commit whose tree is the head's tree, and writing its raw object locally gives the same SHA | [pull_request](runs.md#pull_request) | Hotstage creates its own merge commit, and `<merge-sha>` normalisation covers the difference | Needs a spike |
| 14 | A mechanism to record network egress on Linux, macOS and Windows standard runners, without changing the job's behaviour | [Safety](runs.md#safety-requirements-for-reference-runs) | Record egress on Linux only at first, and say so in each baseline | Partly answered |
| 15 | How to give an entry a pull request base branch other than the default, a title, a body and labels: the payload fixture format | [pull_request](runs.md#pull_request) | Add fields to the entry format | Needs a spike |
| 16 | The dispatch endpoint returns the new run's id (`workflow_run_id`) with status 200, without any extra request parameter. R05: true under API version `2026-03-10`, which the collector pins; under `2022-11-28`, only with `return_run_details: true` | [workflow_dispatch](runs.md#workflow_dispatch) | Find the run by listing the workflow's runs, as for push | Answered: wrong as phrased |
| 17 | Whether GitHub lists a matrix job that is skipped (by its condition, or because a job it needs failed) as one unexpanded job, and with what name. R05, from secondary reports: it is listed once, with an unexpanded name | [Job](units-and-signals.md#job) | The fallback key covers either case; Hotstage must list the job the way GitHub does | Answered, from secondary reports |
| 18 | How to set up the forks in the reference organisation: whether a fork holds the pinned commit when it is no longer on an upstream branch, what to do when two corpus repositories are in one fork network or share a name, and whether large files and Git LFS objects come with the fork | [The reference organisation](runs.md#the-reference-organisation) | Decide per case, and record it in the baseline | Needs a spike |
| 19 | Publishing baselines, logs of third-party workflows included, in a public data repository is allowed by each source repository's licence. It needs a licence check per source repository: a question for P3-03 and for counsel (P1-11) | [Where baselines are stored](baselines.md#where-baselines-are-stored) | Publish, for that repository, only what its licence allows, such as manifests and normalised observations without logs | Open: P3-03 and counsel (P1-11) |

## For research run R05

R05 is desk research on GitHub's API and run semantics. It will answer what documentation and source code can settle, and design a scaled-down empirical pilot, which a later unit runs on GitHub within the low-volume limit of research R03. These are the questions this specification would most like answered, by the desk research or by the pilot:

1. **How often does GitHub disagree with itself?** Run every entry about 10 times on GitHub, and measure, per entry and per signal, how often outcomes and details differ between runs. That tests whether 3 reference runs, with confirmation runs on a difference, classify flakiness well enough ([Why three runs](baselines.md#taking-a-baseline)).
2. **How much does masking hide?** Count the detail values that are unstable on GitHub, by signal. If it is much, look for normalisation rules that would let those values be compared.
3. **How fast do baselines go stale?** Re-take baselines of deterministic entries over 30 days, and measure how often they change, and why: images, runner, moving references or service behaviour. That tests the 30-day refresh.
4. **Are the determinism tags right?** Compare the entries tagged `time-dependent` and `external-content` with those whose results actually change between days, and use the egress records to find untagged entries that fetch changing content.
5. **What does a baseline cost?** The wall time and runner minutes of one baseline of the whole corpus, by operating system.

## Not yet covered

GitHub's workflow syntax has gained features that this specification doesn't yet say how to compare. They are for a later unit, not specified here:

- the step keywords `background`, `parallel`, `wait`, `wait-all` and `cancel`;
- `$/` references to the workflow's own repository;
- `cache-mode`;
- `concurrency` with `queue: max` (up to 100 pending runs, not allowed with `cancel-in-progress`); and
- workflow lockfiles (`.github/workflows/actions.lock`).

8 corpus v1 entries use one of them: 5 use background steps, and 3 have a workflow lockfile. None uses `$/`, `cache-mode` or `queue: max` ([the count](targets.md#workflow-syntax-not-covered-yet)).

## Decisions

The choices that were listed here for decision are approved with the parity targets: see [Decisions](targets.md#decisions).
