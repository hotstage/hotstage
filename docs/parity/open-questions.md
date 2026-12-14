# Open questions

This specification was written before any of the tooling exists, from GitHub's documentation and the corpus. Some of what it relies on must be checked against real GitHub behaviour before the tooling depends on it, and some of its choices should be checked against data. This document lists both.

## For the reference collector (P3-03) to verify

Each item names the assumption, where the specification relies on it, and what to do if it turns out to be wrong.

| # | Assumption to verify | Relied on in | If it is wrong |
| --- | --- | --- | --- |
| 1 | Events that happen while Actions is turned off for a repository don't start runs when Actions is turned on again | [Triggers](runs.md#triggers) | Find another quiet setup, such as setting up refs in a fresh repository before its workflow files exist |
| 2 | For a push whose `before` is the base commit *B*, path filters are evaluated on the two-dot diff *B*..*P′*; for a pull request, on the three-dot diff; and both against at most 300 files | [Choosing the base commit](runs.md#choosing-the-base-commit) | Change how *B* is chosen |
| 3 | Which conclusion GitHub gives a job, and its steps, when the job exceeds `timeout-minutes`: `cancelled` or `timed_out`; and the same for a step's own `timeout-minutes` | [Job conclusion](units-and-signals.md#job-conclusion) | Hotstage reproduces whatever GitHub does; the specification needs no change |
| 4 | The probe step runs, with `if: always()`, after a failure, a cancellation and a job timeout; `continue-on-error` keeps its failure out of the job's conclusion; the runner masks secrets in its output; the JavaScript probe runs on every standard runner and in container jobs, Alpine included; and its log lines aren't truncated | [The probe](units-and-signals.md#the-probe) | Signals the probe can't observe in a case become unobserved in that case |
| 5 | A route to step summaries: whether the runner keeps each step's summary file until the probe runs, or whether there is another route GitHub supports | [Step summaries](units-and-signals.md#step-summaries) | Step summaries stay unobserved, and aren't compared |
| 6 | The job log endpoint's text can be split into steps reliably, and it contains `Process completed with exit code N.`, the `Runner Image` group, `Runner name:`, `Machine name:`, and a `Download action repository ... (SHA:...)` line for every action, nested composite actions included | [Units and signals](units-and-signals.md), [Moving references](runs.md#moving-references) | Use the run's log archive instead, or record what is missing with the probe |
| 7 | Container image digests appear in the logs of `Initialize containers` and of Docker action steps | [Moving references](runs.md#moving-references) | Record digests with the probe, for example from `docker image ls --digests` |
| 8 | `referenced_workflows` lists nested reusable workflows, with the SHA each resolved to | [Moving references](runs.md#moving-references) | Read the SHAs from the logs or the probe |
| 9 | The annotations API reports `::error` as `failure`; what `path` an annotation without a file gets; and which annotations GitHub adds about the platform, to start the platform notice list | [Annotations](units-and-signals.md#annotations), [Maintained lists](results.md#maintained-lists) | Adjust the level mapping and the list |
| 10 | The step names in the job object aren't truncated or changed by GitHub, and the job `name` of a reusable workflow's job is `<caller name> / <called name>` | [Step sequence](units-and-signals.md#step-sequence), [Job display name](units-and-signals.md#job-display-name) | Normalise what GitHub changes, on both sides |
| 11 | Deleting a repository's caches through the API makes them unavailable to the next run at once | [Caches and state](runs.md#caches-and-state) | Wait, or use a fresh repository per run |
| 12 | A push or pull request run can be found by listing runs with `head_sha` *P′* and the event; for a pull request, the run's `head_sha` is the head commit and `github.sha` the merge commit | [Trigger decision](units-and-signals.md#trigger-decision) | Find runs another way |
| 13 | A pull request whose base is an ancestor of its head gets a merge commit whose tree is the head's tree, and writing its raw object locally gives the same SHA | [pull_request](runs.md#pull_request) | Hotstage creates its own merge commit, and `<merge-sha>` normalisation covers the difference |
| 14 | A mechanism to record network egress on Linux, macOS and Windows standard runners, without changing the job's behaviour | [Safety](runs.md#safety-requirements-for-reference-runs) | Record egress on Linux only at first, and say so in each baseline |
| 15 | How to give an entry a pull request base branch other than the default, a title, a body and labels: the payload fixture format | [pull_request](runs.md#pull_request) | Add fields to the entry format |
| 16 | The dispatch endpoint returns the new run's id (`workflow_run_id`) with status 200, without any extra request parameter, as its documentation says on 2026-12-13 | [workflow_dispatch](runs.md#workflow_dispatch) | Find the run by listing the workflow's runs, as for push |
| 17 | Whether GitHub lists a matrix job that is skipped (by its condition, or because a job it needs failed) as one unexpanded job, and with what name | [Job](units-and-signals.md#job) | The fallback key covers either case; Hotstage must list the job the way GitHub does |
| 18 | Whether the upstream histories can be pushed to the reference organisation as they are (size, large files, Git LFS objects), and how to name repositories when two upstream repositories share a name | [The reference organisation](runs.md#the-reference-organisation) | Decide per case, and record it in the baseline |

## For research run R05

The project plan isn't in this repository, so this assumes R05 is an empirical research run on GitHub's behaviour. These are the questions this specification would most like data on:

1. **How often does GitHub disagree with itself?** Run every entry about 10 times on GitHub, and measure, per entry and per signal, how often outcomes and details differ between runs. That tests whether 3 reference runs, with confirmation runs on a difference, classify flakiness well enough ([Why three runs](baselines.md#taking-a-baseline)).
2. **How much does masking hide?** Count the detail values that are unstable on GitHub, by signal. If it is much, look for normalisation rules that would let those values be compared.
3. **How fast do baselines go stale?** Re-take baselines of deterministic entries over 30 days, and measure how often they change, and why: images, runner, moving references or service behaviour. That tests the 30-day refresh.
4. **Are the determinism tags right?** Compare the entries tagged `time-dependent` and `external-content` with those whose results actually change between days, and use the egress records to find untagged entries that fetch changing content.
5. **What does a baseline cost?** The wall time and runner minutes of one baseline of the whole corpus, by operating system.

## For decision

These choices are the most consequential, and are for the project's maintainer to confirm before parity targets are set (P0-13):

- The headline measure: entry parity in full-fidelity mode, with entry-weighted job parity as the progress measure ([The headline measure](parity-rate.md#the-headline-measure)).
- Counting unsupported units and local errors as not matching ([Result categories](results.md#result-categories)).
- The flakiness rules: 3 reference runs, 2 more local runs and up to 3 more reference runs on a difference; local instability counted as a mismatch; quarantine proposed after 3 consecutive flaky suite runs ([Results](results.md#the-procedure)).
- Running a prepared commit rather than the workflow unchanged: deleting uncovered jobs and other workflows, and adding the probe ([The prepared commit](runs.md#the-prepared-commit)).
- Refreshing deterministic baselines every 30 days ([Refreshing a baseline](baselines.md#refreshing-a-baseline)).
- Keeping baselines in a separate public data repository ([Where baselines are stored](baselines.md#where-baselines-are-stored)).
