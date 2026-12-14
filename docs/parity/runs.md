# Running the comparison

This document defines how an entry is prepared and run on both sides so that the runs can be compared: the prepared commit, the identity both sides present, how each trigger is simulated, how state is reset, how moving references and runner images are handled, the determinism classes, the safety requirements for reference runs, when reference runs happen, and how many the rules need. The reference collector (unit P3-03) and the local corpus runner implement it.

The reference organisation is [`hotstage-reference`](https://github.com/hotstage-reference). Its settings, the rules for using it, its capacity and the smoke test that checked it are in [The reference organisation](../reference-org.md). The examples in this specification call it `hotstage-corpus`.

## The reference organisation

Reference runs happen in a GitHub organisation that holds nothing but corpus repositories, besides its profile and the smoke test ([Safety](#safety-requirements-for-reference-runs)). Every repository in it must stay public. Standard GitHub-hosted runners are free only in public repositories, and in private ones Linux and Windows runners have 2 vCPU and 8 GB instead of 4 vCPU and 16 GB, so the targets are stated against GitHub's runners for public repositories ([Virtual machine size](targets.md#virtual-machine-size)). Each entry is run in a fork of its upstream repository there, as legal research R03 recommends ([Decisions](targets.md#decisions)). The fork holds the upstream history, so the pinned commit has the same SHA, and the tags that point into that history. Its name should be the upstream repository's name, as a fork's is by default, because the workspace path (`/home/runner/work/<repo>/<repo>`) and some build tools use it; P3-03 decides what to do when two upstream repositories share a name or a fork network ([Open questions](open-questions.md), item 18).

The repository's owner necessarily differs from upstream's, so conditions such as `github.repository == 'upstream/name'` are false in conformance runs. That is the same on both sides, so it doesn't affect parity, but it does mean conformance runs are not identical to upstream's own runs.

## The prepared commit

Both sides run the **prepared commit** *P′*: a commit whose only parent is the entry's pinned commit *P*, and which changes only files under `.github/workflows/`:

1. **The entry's workflow keeps only its covered jobs.** Every job not in the entry's `jobs` is deleted from the file, so it can't run on either side. The [probe](units-and-signals.md#the-probe) step is added to every remaining job that runs steps, and the probe job is added.
2. **Other workflow files are deleted**, except reusable workflows that the covered jobs call, directly or through each other. Those get the probe step too, and every trigger other than `workflow_call` is removed from them, so that they can only run when called.
3. **Nothing else changes.** The edits are made as text, not by reading and rewriting the YAML, so that comments, anchors, quoting and formatting elsewhere stay byte for byte as they were.

The commit's author and committer are a fixed identity chosen by P3-03, and its dates are *P*'s committer date. *P′* therefore depends only on *P*, the entry and the probe version: the collector and the local corpus runner can each compute it and check that they got the same SHA.

The collector refuses an entry in which a covered job needs a job that isn't covered, because deleting that job would change the covered job's inputs; the entry is then a reference error until it is fixed. No corpus v1 entry does: of the 29 entries with a list of jobs, none has a covered job that needs an uncovered one (checked on 2026-12-13).

## Identity

The local run must present to the workflow exactly what the [primary reference run](baselines.md#what-a-baseline-holds) presented, wherever Hotstage can:

- the repository's owner, name, visibility and default branch, and its git data (the local run fetches from the reference repository, or an exact mirror of it, so branches and tags are the same);
- the commit (*P′*, or the merge commit for a pull request), the ref, the event name and activity type, the dispatch inputs, and the pull request's number, title, body, head branch and base branch;
- the actor and triggering actor (the collector's account);
- the run number, and run attempt 1;
- the workflow's path and ref (`github.workflow_ref`);
- every action, reusable workflow and container image, at the SHA or digest the reference run resolved ([Moving references](#moving-references));
- the names and values of the secrets and variables the entry names.

What can't be made identical (service-assigned ids, service URLs, runner and machine names) is normalised ([Normalisation](normalisation.md#n5-run-identity)). Hotstage builds the event payload itself, from the values above, as it would for a user: payload fidelity is part of what the corpus measures. The reference run's payload is recorded by the probe job, and the differ shows the difference between the two payloads to help explain a mismatch, but the payload isn't a signal.

## Triggers

Every trigger follows the same pattern, **quiet setup, then one trigger**:

1. Turn Actions off for the repository.
2. Set up the refs: push the history, set branches, and remove branches and pull requests left from earlier runs.
3. Delete the repository's Actions caches ([Caches and state](#caches-and-state)).
4. Turn Actions on.
5. Perform the one action that triggers the run, and record when.

Only step 5 may start the entry's workflow. P3-03 must verify that events during step 2 don't start runs once Actions is on again ([Open questions](open-questions.md)).

### Choosing the base commit

Push and pull request triggers compare two commits, and workflows with path filters only run if the change touches a matching path. GitHub's rules, from its [workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) page, checked on 2026-12-13 (research R05):

- Path filters are evaluated against at most **3,000 changed files** on github.com. If more files changed and the matching ones fall outside the first 3,000, the workflow doesn't run.
- A push of more than **1,000 commits**, or a diff that times out, always runs the workflow, whatever its path filters.
- A **tag push** skips path filters.

Hotstage must apply the same rules when it decides locally. The collector chooses the **base commit** *B* so that the filters are actually evaluated:

1. Start with *B* = the first parent of *P*.
2. If the workflow's `paths` or `paths-ignore` filters for the event don't let the change *B*..*P′* through, move *B* to its own first parent, and repeat.
3. Stop at the first *B* that lets the change through, with at most 3,000 changed files and at most 1,000 commits in *B*..*P′*. If there is none, the entry can't be triggered: a reference error, which needs a change to the entry.

The change *B*..*P′* always includes the edits of the prepared commit, so a filter that lists the workflow file itself is satisfied by the first *B*. That is the case for `cli--cli--lint`, which P0-10 noted because its push trigger only fires for Go files and a few other paths: the list includes `.github/workflows/lint.yml`. A filter such as starship's, which lists only `Cargo.toml` and `Cargo.lock` files, moves *B* back until the change includes one. *B* is recorded in the baseline, and the local run uses the same *B*, so Hotstage must reach the same decision from the same two commits.

### push

- **GitHub:** in quiet setup, the branch named by the entry's `trigger.ref` points at *B*. The trigger is a push of *P′* to that branch: a fast-forward, so the event's `before` is *B* and `after` is *P′*.
- **Locally:** Hotstage is given the event name, the ref, *B* and *P′*, builds the push payload, and decides itself whether the workflow runs, applying its branch and path filters.

### pull_request

- **GitHub:** in quiet setup, the base branch points at *B*, and a head branch, `hotstage/<entry id>`, points at *P′*. The trigger is opening a pull request from the head branch to the base branch, in the same repository, with a fixed title and body (or those of the entry's payload fixture, once fixtures exist). GitHub creates a test merge commit *M* and runs the workflow on it, with the ref `refs/pull/<n>/merge`, where *n* is the new pull request's number. The number in an entry's `trigger.ref` (`refs/pull/1/merge` in every v1 entry) is a placeholder, as the entries' notes say: only its form is used. Because *B* is an ancestor of *P′*, *M*'s tree is *P′*'s tree. The collector records *M*'s raw commit object, the pull request's number, and *B*. When the run completes, the collector turns Actions off before it closes the pull request, so that closing it triggers nothing.
- **Locally:** Hotstage is given the event, the activity type (`opened` unless the entry says otherwise), the base and head branches, *B*, *P′*, the number and *M*'s raw object, from which it recreates *M* with the same SHA. It builds the payload and decides whether the workflow runs.

The base branch is the upstream default branch. The entry format doesn't yet say which branch a pull request targets; at least one v1 entry needs another (its `requirements.other` says the pull request must target a release branch). P3-03 must handle that, for example through payload fixtures. Pull requests from forks, which get no secrets and a read-only token, are not simulated in this version.

The default title must not make common checks fail for reasons that have nothing to do with the run: it is `chore: run the Hotstage conformance suite`, which follows Conventional Commits, and the body is a fixed paragraph.

### workflow_dispatch

- **GitHub:** in quiet setup, the branch named by `trigger.ref` points at *P′*. The trigger is `POST /repos/{owner}/{repo}/actions/workflows/{workflow}/dispatches` with that ref and the entry's `inputs` (at most 25). Under REST API version `2026-03-10`, which the collector pins ([Units and signals](units-and-signals.md)), it answers 200 with the run's id, `workflow_run_id`; under `2022-11-28` it does so only when the request sets `return_run_details: true`. The smoke test of unit P0-14 confirmed both on 2026-12-14 ([The reference organisation](../reference-org.md#the-dispatch-response)). The collector sends `2026-03-10` and no `return_run_details`, which that version no longer has, and treats any answer other than 200 with a `workflow_run_id` as an error: it never has to find a dispatched run by listing runs.
- **Locally:** Hotstage is given the event, the ref and the inputs, and applies the inputs' defaults and types itself.

## Caches and state

- **Empty cache.** Every run, on both sides, starts with no Actions cache: the collector deletes all the repository's caches in quiet setup, and the local run starts with an empty cache store. Within a run, jobs share the cache as on GitHub. Otherwise a run would restore what an earlier one saved, change `cache-hit` outputs, and skip steps.
- **No overlap.** An entry's runs, reference and local, never overlap, and no other entry's runs use the same repository at the same time.
- **Separate runs.** Reference runs are separate workflow runs, never re-runs, which share caches and artifacts with their first attempt.
- **Fresh machines.** In full-fidelity mode, each local job gets a fresh virtual machine, as on GitHub. Fast mode's warm machines are part of that mode's trade-offs, and its rates are reported separately ([Modes](parity-rate.md#modes)).

## Moving references

Actions and reusable workflows are referenced by tags (`@v4`) and branches (`@main`), and container images by tags (`postgres:16`). All of them can point to something new tomorrow. So:

1. **The reference run resolves and records every reference.** The baseline records, for every job:
   - each action reference, including actions used inside composite actions, and the commit SHA it resolved to, from the runner's `Download action repository '<action>@<ref>' (SHA:<sha>)` log lines;
   - each reusable workflow and its SHA, from the run's `referenced_workflows`;
   - each container image (job containers, service containers, `docker://` steps, Docker actions' published images) and its digest, from the container steps' logs.
2. **All reference runs of a baseline must agree.** If the valid reference runs resolved any reference differently (a branch moved during the baseline), the baseline is discarded and taken again. If they disagree again, the entry is a reference error.
3. **The local run uses exactly those SHAs and digests.** When the runner asks Hotstage where to download an action, Hotstage answers with the recorded SHA; reusable workflows are expanded at their recorded SHA; images are pulled by digest. A reference that isn't in the record, because the local run needed something the reference run didn't, is resolved normally, and the comparison records it as an **unpinned reference**.

This covers everything the runner and the orchestrator resolve. It doesn't cover what a workflow fetches by other means: a `git clone` of a branch, a script downloaded from a branch, another repository checked out at a branch, a base image in an action's Dockerfile, or a package registry's latest version. Those can't be pinned without changing the workflow, so they make an entry [external-content](#determinism).

## Runner images

Preinstalled software differs between image versions, and GitHub updates its images often. So:

- **Recorded on both sides.** Each job's log names its runner image and version, in the `Runner Image` group of `Set up job`, and its runner version. Hotstage's images must describe themselves the same way, with the name and the [runner-images](https://github.com/actions/runner-images) version they were built from.
- **Related, per job.** Each compared job gets an **image relation**: `same` if the local image name and version equal those of every valid reference run of the job; `different` if they don't (with "mixed" noted when the reference runs used more than one version, as can happen while GitHub rolls out an image); `unknown` if either side doesn't say. An entry's relation is the worst of its jobs': `different`, then `unknown`, then `same`.
- **Reported, not discounted.** A mismatch is a mismatch whatever the relation, because a user on an older image gets the older image's behaviour. Every mismatch lists both image versions, rates are broken down by relation ([Breakdowns](parity-rate.md#other-breakdowns)), and the share of jobs with `same` measures how well full-fidelity mode keeps up with GitHub's images.
- **Declared.** When Hotstage knows that its image differs from GitHub's current one, its fidelity report says so as a difference.

A `-latest` label moving to a new operating system release shows up as a different image name, and needs a baseline refresh ([Refreshing a baseline](baselines.md#refreshing-a-baseline)).

## Determinism

Entries fall into four classes. An entry can be in more than one; one in none of the last three is **deterministic** as far as anyone knows. The corpus records the classes in an entry's optional [`determinism`](../../corpus/README.md#determinism) field, from format 1.2.

| Class | When an entry is in it | How it is handled |
| --- | --- | --- |
| deterministic | The field is absent | The baseline is reused until it is refreshed ([Baselines](baselines.md#refreshing-a-baseline)) |
| `time-dependent` | Its results depend on the date or time of the run: a check against today's date, durations written to outputs or summaries, timestamps in artifacts | **Volatile**: see below |
| `external-content` | Its results depend on content outside the pinned commit and the resolved references, which changes over time: latest or nightly releases, vulnerability and advisory databases, links checked on the web, scripts or repositories fetched from a branch, public APIs | **Volatile**: see below |
| `moving-refs` | A covered job, or a local action or local reusable workflow it uses, references an action or reusable workflow by a branch name | Pinned like every reference, above. Its baselines are more likely to disagree and be retaken, and a refresh is expected to change its resolved SHAs; [attribution](baselines.md#telling-changes-apart) treats that as upstream movement |

**Volatile entries** (`time-dependent` or `external-content`) are judged only in suite runs that have same-day reference runs: those of the release and weekly [reference cycles](#reference-cycles). In those suite runs they get a fresh baseline, and their runs are **interleaved**: the first local run starts after the first reference run completes and before the second starts, and all of the entry's runs in the suite run start on the same UTC day ([The procedure](results.md#the-procedure) gives the order, and what happens if that fails). Values that change by the hour, such as durations, then differ between the reference runs and are masked as [unstable values](results.md#unstable-values); values that change by the day, such as a date, are the same on both sides; and external content has the least time to change between the two sides. The egress record ([Safety](#safety-requirements-for-reference-runs)) shows what each run fetched. In every other suite run, a volatile entry has no baseline from the same day, so it is reported as [no fresh baseline](results.md#no-fresh-baseline) and left out of the rate.

Almost every entry downloads packages, so `external-content` is not for every entry with `network: internet`. It is for entries whose results are expected to change as the content changes. Installing pinned versions, or versions fixed by a lock file, doesn't count.

**How the v1 entries were tagged.** On 2026-12-13, for unit P0-12:

- `moving-refs` was found mechanically: every `uses:` in the covered jobs, and in the local actions and local reusable workflows they use, at the pinned commit, whose ref is a branch of the referenced repository (`GET /repos/{owner}/{repo}/branches/{ref}` answers 200). Some branches look like tags: `ruby/setup-ruby@v1` is a branch. References inside remote actions and remote reusable workflows weren't scanned.
- `time-dependent` and `external-content` were found by reading the P0-11 notes in each entry's `requirements.other` and the covered jobs of every entry whose workflow downloads, clones, checks or audits something at run time, or reads the clock.

## Safety requirements for reference runs

The reference collector (P3-03) must meet these requirements. Reference runs use real GitHub runners with a real `GITHUB_TOKEN`, on workflows written by other people.

1. **Only covered jobs run.** The prepared workflow contains only the covered jobs and the probe job, and the collector checks this by parsing *P′* before pushing it. It refuses entries in which a covered job needs an uncovered one. After each run, it checks the run's jobs: any job that is neither covered, nor a job of a reusable workflow a covered job calls, nor the probe job, is a safety incident. The collector cancels the run, turns Actions off for the repository, records the incident and proposes quarantining the entry.
2. **Only named secrets and variables.** The repository has exactly the secrets named in the entry's `requirements.secrets` and the variables named in `requirements.variables`, with values the project controls. They are never credentials for third-party services, and their values are never published. No organisation or environment secrets or variables are visible to corpus repositories. The organisation's default `GITHUB_TOKEN` permission is read-only, and Actions may not create or approve pull requests.
3. **Egress is monitored.** Every reference job's network connections (destination host or address, port, protocol, time) are recorded and checked against the entry's `requirements.network`. Any connection outside GitHub's services from an entry with `none` or `github`, and any destination not seen in earlier baselines, is reviewed before the baseline is published. P3-03 must choose a mechanism that works on Linux, macOS and Windows standard runners and is the same on both sides; a step added to the prepared commit before each job's own steps is one candidate. Locally, Hotstage records each virtual machine's connections from the host.
4. **Isolation.** The organisation holds nothing but corpus repositories, its profile repository (`.github`) and the smoke test (`smoke`), which runs only when dispatched by hand. No GitHub Apps or webhooks are installed except the collector's. Features that act on their own are off: Dependabot updates, code scanning default setup, GitHub Pages and similar. An entry's runs are sequential, and never share a repository with another entry's runs at the same time.
5. **Audit before and after.** The collector snapshots the repository's and the organisation's visible state before and after each run: refs and tags, releases, issues, pull requests and their comments and labels, deployments and environments, packages, Pages, check runs and commit statuses. Any change other than the collector's own (its branches and pull request) and the run's own (its check runs, artifacts and caches) is a safety incident.
6. **Time limits.** The collector cancels a run that exceeds the entry's [run time limit](results.md#the-run-time-limit): the longer of 7 hours and twice the entry's longest valid run.
7. **A kill switch.** One action stops all reference activity, by turning Actions off for the whole organisation.
8. **Publishing.** Logs are scanned for secrets before they are published. Artifact manifests (names, files, sizes and hashes) are published; artifact contents aren't by default.

## Reference cycles

A **suite run** is a local run of every active entry, compared against the stored baselines ([The parity rate](parity-rate.md)). It uses no GitHub volume, so it can run as often as the reference hosts allow, nightly included; its cadence is set in unit P2-14. Reference runs happen separately, in **reference cycles**, on the schedule from research run R06:

1. **Until GitHub (unit P0-16) or counsel (unit P1-11) answers** the questions on reference runs, the only reference runs are those of the [R05 pilot](#the-r05-pilot).
2. **Then, a release cycle for each Hotstage release.** Every entry gets a new baseline, of 3 runs (5 in a stratum the pilot moves to 5; see [Decisions](targets.md#decisions)). The suite run on the same day judges the release against them. The release's attribution also runs the previous release against the new baselines, locally ([Telling changes apart](baselines.md#telling-changes-apart)).
3. **And a weekly sentinel cycle.** Every deterministic entry gets 1 **sentinel run**, compared with its stored baseline to detect drift ([Refreshing a baseline](baselines.md#refreshing-a-baseline)). Every volatile entry gets a fresh baseline, interleaved with the local runs of that day's suite run, so that it can be judged ([Determinism](#determinism)).
4. **There are never nightly reference runs.**

Extension runs ([The procedure](results.md#the-procedure), step 6) are reference runs, so they are taken only in a reference cycle: an entry that needs them in another suite run keeps its result from step 5 until the next cycle takes them, and they then go into its baseline.

### Capacity and pacing

A cycle must stay within GitHub's limits for the reference organisation, on GitHub Free: 20 concurrent jobs, at most 5 of them macOS; and at most 80 content-creating REST requests a minute and 500 an hour, which include pushes, branches, pull requests and, to be safe, dispatches. GitHub asks for mutating requests to be made one at a time, at least one second apart. [The reference organisation](../reference-org.md#capacity) gives the limits and their sources, checked on 2026-12-13. R06 estimates that a cycle with 3 runs per entry takes about **7.6 hours** at these limits, so a cycle that judges volatile entries must start early enough in the UTC day for each volatile entry's runs to start on that day.

## Reference run volume

How many runs on GitHub the schedule needs, as input for unit P0-16 (the questions to GitHub). Prices and minute allowances are left out: standard runners are free in public repositories ([The reference organisation](../reference-org.md#capacity)). The counts are from [the subset tables](targets.md#subsets), for the 200 active entries of corpus v1, for the current rule, 3 reference runs per baseline, and for 5.

**What a workflow run holds.** Each reference run runs the entry's job units plus the probe job, which runs on `ubuntu-latest` and so counts as Linux x64. The 200 entries have 722 job units whose platform is known, so one reference run of every entry is 922 jobs. 11 entries have matrices built at run time, whose job units can't be counted in advance, so every job count below is a lower bound.

**Assumptions.**

- One Hotstage release, and so one release cycle, every 30 days, and a weekly cycle every 7 days: 30 / 7 = 4.29 weekly cycles in 30 days.
- Every reference run is valid. Each invalid run adds one more, up to 5 attempts per baseline ([Taking a baseline](baselines.md#taking-a-baseline)), and a baseline whose runs resolved references differently is taken again.
- 26 entries are volatile and get a full baseline in every cycle; the other 174 get one in each release cycle and a sentinel run in each weekly cycle. Baselines retaken because a sentinel run differed, or for other refresh triggers (a run key change, a label moving, a new spec version), are left out.
- **Extension runs:** 10 entries a cycle (5% of entries: a 20% mismatch rate, the level of the phase 3 target, with 1 mismatch in 4 needing extension), each with 3 more runs, which covers the extensions held over from the suite runs since the last cycle. The upper bound is 40 entries a cycle. With 5 reference runs, extension is still counted as 3 more runs.
- Extension runs have the corpus's average jobs per run: 4.61 (722 job units and 200 probe jobs over 200 entries).
- These figures depend on how often GitHub disagrees with itself, and will be restated with intervals from the pilot.

**Job units by operating system,** for all entries and for the volatile ones:

| | Linux x64 | Linux arm64 | macOS arm64 | macOS x64 | Windows x64 | Windows arm64 | All |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Entries with jobs there | 188 | 17 | 46 | 10 | 47 | 8 | 200 |
| Job units, all entries | 508 | 20 | 84 | 10 | 92 | 8 | 722 |
| Job units, volatile entries | 107 | 7 | 21 | 1 | 29 | 0 | 165 |

**Totals:**

| | Workflow runs, 3 per baseline | Jobs, 3 per baseline | Workflow runs, 5 per baseline | Jobs, 5 per baseline |
| --- | ---: | ---: | ---: | ---: |
| Release cycle: baselines of all 200 entries | 600 | 2,766 | 1,000 | 4,610 |
| Release cycle, with extension runs | 630 | 2,904 | 1,030 | 4,748 |
| Release cycle, upper bound (40 entries extended) | 720 | 3,319 | 1,120 | 5,163 |
| Weekly cycle: 174 sentinel runs | 174 | 731 | 174 | 731 |
| Weekly cycle: baselines of the 26 volatile entries | 78 | 573 | 130 | 955 |
| Weekly cycle, with extension runs | 282 | 1,442 | 334 | 1,824 |
| Weekly cycle, upper bound | 372 | 1,857 | 424 | 2,239 |
| Other suite runs | 0 | 0 | 0 | 0 |
| 30 days: one release cycle and 4.29 weekly cycles | 1,839 | 9,086 | 2,461 | 12,567 |
| 30 days, upper bound | 2,314 | 11,279 | 2,937 | 14,760 |

**Jobs by operating system,** with 3 and then 5 reference runs per baseline:

| | Linux x64 | Linux arm64 | macOS arm64 | macOS x64 | Windows x64 | Windows arm64 | All |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Release cycle, 3 runs | 2,230 | 63 | 265 | 32 | 290 | 25 | 2,904 |
| Release cycle, 5 runs | 3,646 | 103 | 433 | 52 | 474 | 41 | 4,748 |
| Weekly cycle, 3 runs | 1,080 | 37 | 139 | 14 | 164 | 9 | 1,442 |
| Weekly cycle, 5 runs | 1,346 | 51 | 181 | 16 | 222 | 9 | 1,824 |
| 30 days, 3 runs | 6,860 | 222 | 859 | 89 | 992 | 65 | 9,086 |
| 30 days, 5 runs | 9,416 | 322 | 1,207 | 118 | 1,424 | 81 | 12,567 |

Linux x64 includes the probe jobs. Extension jobs are split by the corpus's average per run, and each cell is rounded on its own, so a row may differ from its total by 1 or 2. A workflow run usually has jobs on one operating system, but 49 entries have jobs on more than one, so runs aren't split by operating system.

**Compared with R06.** R06 estimated about 1,467 runs a month: 600 for a release cycle and 200 for each of 4.33 weekly cycles. The figure above is higher, about 1,839 in 30 days, for two reasons: a volatile entry needs at least 2 same-day reference runs to be judged at all, because a signal observed in fewer than 2 valid reference runs isn't compared ([Comparing a signal](results.md#comparing-a-signal)), so it gets a full baseline weekly, not 1 run; and extension runs are counted.

**Rejected: reference runs in every nightly suite run.** Version 2 of this specification gave volatile entries a fresh baseline in every suite run, and assumed one suite run a night. That needed about 108 runs a night and 3,762 in 30 days with 3 runs per baseline (160 and 5,670 with 5; upper bounds 6,462 and 8,370), most of it for volatile baselines: 2,340 of the 3,762. It was rejected for the schedule above, which needs about half as many runs, and keeps the volume low as research R03 recommends.

| Nightly option (rejected) | Workflow runs, 3 per baseline | Jobs, 3 per baseline | Workflow runs, 5 per baseline | Jobs, 5 per baseline |
| --- | ---: | ---: | ---: | ---: |
| One nightly suite run, total | 108 | 711 | 160 | 1,093 |
| Upper bound, 40 entries extended | 198 | 1,126 | 250 | 1,508 |
| 30 days: 30 nightly runs and one refresh | 3,762 | 23,532 | 5,670 | 36,454 |
| 30 days, upper bound | 6,462 | 35,979 | 8,370 | 48,901 |

### The R05 pilot

The empirical pilot that research run R05 designs is a separate, one-off volume, before the corpus runs at scale: **about 531 runs on GitHub over 5 weeks.**

| Stage | What | Runs | Linux | macOS | Windows |
| --- | --- | ---: | ---: | ---: | ---: |
| A | 60 entries, 5 runs each on the same day | 300 | 219 | 39 | 42 |
| B | 40 entries, 4 more runs each over 30 days | 160 | 117 | 21 | 22 |
| C | Egress-audit runs | 40 | 29 | 5 | 6 |
| Spikes | Runs to check single assumptions, about 31 | 31 | 23 | 4 | 4 |
| All | | 531 | 388 | 69 | 74 |

R05 assumed 70% Linux, 15% macOS and 15% Windows (372, 80 and 79 runs). The split above uses the corpus's real mix instead, by job units: 528 Linux (73.1%), 94 macOS (13.0%) and 100 Windows (13.9%) of 722, rounded so each stage adds up. It is a proportional split, not a count of particular runs. If egress is recorded on Linux only at first ([Safety](#safety-requirements-for-reference-runs)), stage C's 40 runs would all be Linux.
