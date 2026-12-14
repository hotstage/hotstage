# Conformance corpus v1

Corpus v1 is the first full set of entries in the [conformance corpus](../../corpus/README.md): the yardstick for Hotstage's parity score. Later work will run every entry on GitHub, in a reference organisation, and locally, and compare the results. So each entry must be real, representative, safe to run, legally clean, and weighted towards what users complain about, as measured by the [complaint census](complaint-census.md).

This document sets out the selection criteria and the coverage targets, written before the harvest, and then the method and results of the harvest that followed them.

- **Criteria and targets set:** 2026-12-13, before any candidate was collected.
- **Harvested:** 2026-12-13. Results tables: [corpus-v1-results.md](corpus-v1-results.md).

## Selection criteria

A workflow becomes an entry only if it meets every criterion below. The harvest tooling applies the criteria it can check automatically; a person then reads every workflow that passes, and everything it runs, before it is selected. When in doubt, the workflow is excluded, and the reason is recorded.

### Repository

1. **Licence.** GitHub detects an OSI-approved licence for the repository at the pinned commit: an id in [`osi-licences.schema.json`](../../corpus/schema/osi-licences.schema.json), as the entry schema requires. Repositories for which GitHub reports no licence, `NOASSERTION` or `other` are left out of v1 rather than checked by hand, so that every v1 licence uses one method (`github-api`).
2. **Public and live.** The repository is public, not archived, not a fork, and not disabled.
3. **Active.** The default branch's latest commit is no older than 12 months: committed on or after 2025-12-13.

### Workflow

1. **Exists at the pin.** The workflow file is in `.github/workflows/` at the pinned commit, which is the default branch's current commit when the harvest ran, and it parses as YAML with at least one job.
2. **Trigger.** The workflow runs on `push`, `pull_request` or `workflow_dispatch`. The entry simulates, in order of preference:
   1. a `push` to the default branch, if the workflow's push filters let that branch through;
   2. a `pull_request` opened against the default branch, if its filters allow it;
   3. a `workflow_dispatch`, with every required input given a value from its default or its first option. A required input with neither is a reason to exclude.

   Path filters are allowed. An entry with path filters says so in `requirements.other`, because the simulated event must change a matching path.
3. **Standard runners only.** Every covered job runs on a GitHub-hosted standard runner, after matrix expansion: each `runs-on` resolves to labels in the table in [corpus/README.md](../../corpus/README.md#platforms), checked on 2026-12-13. Excluded: self-hosted runners, larger runners, runner groups, labels GitHub has retired (such as `ubuntu-20.04`, `macos-13` and `windows-2019`), and `runs-on` expressions that can't be resolved from the workflow.
4. **Affordable.** The covered jobs expand to at most 30 jobs, so that one run of the corpus stays within what a free reference organisation can run in a few hours.
5. **Readable.** The workflow, together with the local actions and local reusable workflows it uses, is at most 400 lines, so that a person can read and check all of it.

### Safe to run

The reference organisation will run every entry on GitHub with a real `GITHUB_TOKEN`. An entry must not change anything outside its own run. A workflow is excluded, or limited to a subset of its jobs, if a covered job, or any action it uses, would:

1. **deploy**: to GitHub Pages, a cloud provider, a server, or any environment;
2. **publish** packages, images or other build outputs to any registry or store, such as `npm publish`, `cargo publish`, a PyPI upload or `docker push`;
3. **create releases or tags**, or update them;
4. **push commits** or branches, or open pull requests;
5. **comment on, label, close, or otherwise change** issues, pull requests, discussions, check runs or commit statuses;
6. **send notifications**, by chat, email, webhook or any other channel; or
7. **write to anything outside the job**: coverage and analysis services (such as Codecov, Coveralls or SonarCloud), code scanning results, dependency graphs, attestations, remote caches with credentials, cloud storage, or any other external system.

Within the run, uploading artifacts and saving to the Actions cache are allowed: they write to the run's own storage, and they are features the corpus must cover. Reading from the network, such as package registries and GitHub's API, is allowed.

The tooling flags every step that may do any of the above: known publishing, deployment, release, commenting and notification actions; commands such as `git push`, `gh release`, `gh pr comment` and `curl -X POST`; scripts in `actions/github-script`; write permissions for the `GITHUB_TOKEN`; and any use of secrets. The reader checks each step and each action used, including the steps of composite actions and local reusable workflows. A job is left out of an entry if it has an unsafe step, and so is every job that needs it. If no job is left, the workflow is excluded.

### Secrets

1. **Mostly secrets-free.** At least 90% of v1 entries need no secret other than `GITHUB_TOKEN`.
2. **Recorded and flagged.** An entry that reads a secret lists its name in `requirements.secrets`, and its `provenance.selection` says why it was worth including anyway. A secret that would let a job write outside the run is a reason to exclude, whatever the job does with it.

### Diversity

1. **At most 2 entries per repository and 5 per owner,** so that no project's habits dominate.
2. **A spread of language ecosystems**, judged by the repository's primary language: at least 15 ecosystems, none with more than 15% of the entries.
3. **Popular and smaller repositories.** At least 20% of entries from each of three bands of stars: under 1,000, 1,000 to 9,999, and 10,000 or more.

## Coverage targets

Totals:

- **About 200 entries**, between 190 and 210.
- **Operating systems:** at least 30 entries with a macOS job, at least 30 with a Windows job, and at least 15 with an arm64 job on Linux or Windows. Because `macos-latest` and most macOS labels run on arm64, macOS arm64 jobs are counted, but not towards the 15. The rest are Linux x64.

Features: every feature in [`features.yaml`](../../corpus/features.yaml) in at least 5 entries, where real workflows that meet the criteria allow it. Any feature that can't reach 5 is reported, with why.

The census's top workflow-related categories are oversampled: their features get higher targets, in proportion to how much users complain about them. Categories about the tool itself (`cli-ux`, `setup-images`, `stability`, `container-engines`, `host-os`, `runner-service`) don't map to workflow features, so they get no targets here. Each row's census rank is from the all-time ranking in [complaint-census-results.md](complaint-census-results.md#ranking-all-time-1637-items).

| Census category (rank) | Feature | Target |
| --- | --- | ---: |
| Environment drift (1) | `setup-toolchain` | 100 |
| | `preinstalled-tools` | 60 |
| | `system-packages` | 30 |
| | `github-path` | 60 |
| Action resolution and runtime (2) | `javascript-action` | 150 |
| | `composite-action` | 30 |
| | `docker-action` | 15 |
| Expressions and contexts (4) | `expression-functions` | 40 |
| | `hash-files` | 25 |
| | `conditionals` | 60 |
| Workspace checkout and files (5) | `git-history` | 25 |
| | `git-submodules` | 15 |
| | `local-action` | 15 |
| | `git-lfs` | 5 |
| Reusable workflows and composite actions (6) | `reusable-workflow` | 15 |
| Artifacts and cache (11) | `cache` | 60 |
| | `artifacts` | 25 |
| Event payloads and triggers (13) | `event-filters` | 60 |
| | `event-payload` | 15 |
| Matrix and strategy (14) | `matrix` | 80 |
| | `matrix-include-exclude` | 30 |
| | `matrix-controls` | 30 |
| | `dynamic-matrix` | 10 |
| Service containers and networking (15) | `services` | 20 |
| | `container-job` | 10 |
| Docker inside jobs (18) | `docker-in-job` | 10 |

Every other feature has a target of 5.

The selection doesn't trade the criteria for coverage: a target that real, safe workflows can't meet stays missed, and is reported.

## Method

The harvest ran on 2026-12-13 with the scripts in [tools/corpus](../../tools/corpus/). Its data, metadata only, is in [data/corpus-harvest](../../data/corpus-harvest/), and the full results tables are in [corpus-v1-results.md](corpus-v1-results.md). Every query, cut-off and limit is in [`harvest.json`](../../tools/corpus/harvest.json).

1. **Discovery.** Two kinds of search, with every request logged in `queries.csv`:
   - 50 code searches in `.github/workflows`, one per feature or platform that plain popularity would under-sample, such as `shell: python`, `background: true`, `windows-11-arm` and `lfs: true`; and
   - 120 repository searches, one for each of 40 languages in each of the three star bands, limited to public, unarchived, non-fork repositories pushed to since the activity cut-off.

   Together they found 7,745 repositories: 4,232 through code search and 3,513 through repository search only.
2. **Fetching.** `fetch.py` pinned each repository's default branch, and read its metadata, every workflow and every action those workflows use. It read 7,700 repositories; 45 failed after retries on server errors and were left out (see [Limitations](#limitations)).
3. **Screening.** `screen.py` applied every criterion that can be checked automatically to the 45,630 workflow files, and left 13,327 eligible: licence, activity, trigger, standard runners after matrix expansion, size, and the unsafe actions and commands listed in [`rules.py`](../../tools/corpus/rules.py). A job with an unsafe step was left out, with every job that needs it, and the rest of the workflow kept. Screening also suggested each workflow's features, and flagged what a reader must check: `actions/github-script`, write permissions, secrets, and actions whose metadata it couldn't read.
4. **Selection.** `choose.py` picked workflows one at a time, each time the one that did most for the targets still unmet, within the caps per repository and per owner. It passed over workflows whose every job is guarded to the original repository, and, once a reader had excluded 3 workflows of a repository and included none, that repository's other unread workflows.
5. **Reading.** Every selected workflow was read in full, with everything it runs: its local and remote reusable workflows, its local actions, the steps of remote composite actions, and the type and source of every other action. For each one, the reader confirmed it safe or excluded it, corrected its features, and recorded the reason in `review.csv`. Exclusions brought new workflows into the selection, which were read in turn, until every selected workflow had been read and included: 371 workflows read for 197 entries. The reader limited 22 included workflows to a subset of their jobs, set the trigger of 6, and corrected the features of 12.
6. **Entries.** `entries.py` confirmed that each workflow is unchanged at its pin, read the licence GitHub detects at the pin, and wrote the entry in format 1.1.

   For 16 pinned commits, GitHub's licence API answered `NOASSERTION`, although the licence file at the commit is the same blob as on the default branch, where GitHub detects an OSI licence. Those entries take the licence from the default branch and record it with the `manual` method and a note saying so. The reader read each of the 16 files and confirmed the licence: the MIT, Apache 2.0 and AGPL 3.0 texts match their standard terms word for word, and the GPL 2.0 text is the standard one. This departs from the first licence criterion, which leaves `NOASSERTION` repositories out so that every licence uses the `github-api` method: the files are identical to the ones GitHub does recognise, so leaving the workflows out would have excluded them for an API quirk, not their licence (see [Licences](../../tools/corpus/README.md#licences)).

The run took about 14 minutes of machine time: discovery about 5 minutes, paced by the code search rate limit; fetching about 8 minutes; screening 25 seconds; each selection 10 seconds; entries 20 seconds; the report 2 seconds. Reading took most of the effort.

The corpus already held 3 hand-written entries from the format work. They meet the criteria and are counted in the totals, and within the caps.

## Results

The corpus has **200 entries**: 197 from the harvest and the 3 written by hand.

| Stage | Count |
| --- | ---: |
| Repositories found | 7,745 |
| Workflows screened | 45,630 |
| Eligible after screening | 13,327 |
| Workflows read | 371 |
| Included after reading | 198 |
| Excluded after reading | 173 |
| Entries | 200 |

One included workflow isn't an entry: the selection passed it over once the others covered what it brings.

**Automatic exclusions.** The most common reasons were no licence detected by GitHub (10,173 workflows, mostly whole repositories), no usable trigger (6,504), and jobs that comment on or label issues and pull requests (2,181). Release, deployment, publishing and push jobs together removed 3,130 more workflows. The full table is in the [results](corpus-v1-results.md#automatic-exclusions).

**Exclusions after reading.** The reader excluded 173 workflows. The commonest reasons were:

- `not-representative` (65): mostly repeats of an entry already selected, such as the same Gradle wrapper validation, typos, codespell or pre-commit action, workflows whose only step echoes a line, and workflows that pass every criterion but add nothing the selected entries don't already cover;
- `repository-specific` (20): jobs that only work in the original repository;
- unsafe side effects screening missed (69 in all): comments, labels, review dismissals and issue locks through the API (18); releases (12); pushes and opened pull requests (12); publishing (10); deployments (8); writes to external services (6); and notifications (3); and
- services outside GitHub (10), required secrets (7), and workflows too heavy to run (2).

One selected workflow downloaded and ran a cryptocurrency miner under a misleading step name. Screening now flags miners as `external`.

**Operating systems.** 46 entries have a macOS job, 47 a Windows job, and 19 an arm64 job on Linux or Windows (17 Linux, 8 Windows); 46 have a macOS arm64 job. 135 entries run on Linux x64 only. All three targets are met.

**Features.** Every feature reaches its target. Seven features have exactly 5 entries: `environments`, `background-steps`, `local-run-guard`, `git-lfs`, `secrets`, `variables` and `oidc`. For each of them the pool held few safe, readable workflows: environments and OIDC are mostly used for deployment, and the new background step syntax is still rare. The [coverage table](corpus-v1-results.md#feature-coverage) shows each feature against the operating systems.

**Ecosystems and popularity.** The entries span 84 primary languages; the largest, Rust, has 16 entries (8.0%). The star bands hold 79 entries under 1,000 stars (39.5%), 60 from 1,000 to 9,999 (30.0%) and 61 of 10,000 or more (30.5%). Every diversity criterion is met: no repository has more than 2 entries, and no owner more than 2.

**Triggers.** 120 entries simulate a push, 62 a pull request and 18 a dispatch.

**Secrets.** 4 entries (2%) need a secret other than `GITHUB_TOKEN`, well within the 10% allowed. In each, the secret is optional or only feeds a build setting, and the jobs that would use it to write outside the run are left out; the [results](corpus-v1-results.md#entries-that-need-secrets) list them.

## Corrections after publication

The first published version of the harvest data replaced workflow paths and action names that name certain products with hashes, and excluded 5 workflows for their names alone. That went beyond the project's attribution rule, which governs only how Hotstage's own commits and pull requests credit the tools used to make them, not third-party data. The follow-up restored every name, removed the hashing and the `naming` exclusion from the tooling, and read the 5 workflows again against the criteria above only.

All 5 pass. One adds coverage: a Python test matrix on Linux, macOS and Windows with a `shell: python` step, a feature that had exactly 5 entries, with only 2 on macOS and Windows. It replaced the entry that added least, a manual workflow whose only step is `exit 0` and which exercises no feature. The other 4 add no feature or platform that the selected entries don't already cover, and are recorded as `not-representative` with that reason.

## Census reflection

The [census categories table](corpus-v1-results.md#census-categories) compares each category's share of complaints with the share of entries that exercise one of its features.

- The top categories are covered by most entries: environment drift by 74.0%, action resolution and runtime by 96.0%, expressions and contexts by 54.5%. Their oversampled targets were met with room to spare, because almost every real workflow sets up a toolchain and runs JavaScript actions.
- Shares of entries are much higher than shares of complaints for nearly every category, because one workflow exercises many features. The corpus can't mirror the census proportions; what it can do is make sure that the features users complain about most are exercised the most often, and on every platform. It does.
- The weakest categories are those the safety criteria hold back: secrets and variables (4.5% of entries), OIDC (2.5%) and the guards users add for local runs (2.5%). Secrets and OIDC mostly appear in jobs that deploy or publish, which v1 excludes. Their share of complaints is small too (2.4%, 0.5% and 0.6%), but a later version should look for safe workflows that use them, or write fixtures that do.
- Service containers and Docker inside jobs (15.0% and 7.5% of entries) meet their targets, but mostly on Linux: GitHub supports service containers only there.

## Limitations

- **Unfetched repositories.** 45 repositories found by search couldn't be read, because of repeated server errors, and are missing from the pool.
- **Search bias.** Code search returns at most 1,000 results a query, and ranks them its own way, so the pool over-represents what the queries asked for. Repository search favours popular and recently pushed projects.
- **Heuristic screening and features.** Screening and feature detection are heuristics. The reader checked every selected workflow, but workflows that screening wrongly excluded were never seen, and unselected eligible workflows were never read.
- **Repository-guarded and exhausted repositories.** Selection passed over workflows guarded to their own repository, and the unread workflows of repositories with 3 exclusions and no inclusion. Some of them would have been fine.
- **Runner labels.** `runs-on` taken from a job's outputs, or from a matrix built at run time, can't be resolved, so those jobs were left out. Labels not in the platform table on 2026-12-13, such as new Xcode-specific macOS images, were treated as non-standard.
- **Placeholder pull request numbers.** An entry that simulates a pull request uses a placeholder number in its ref; a run uses the number of the pull request it opens.
- **Floating references.** The pins fix each workflow, but not the actions and remote reusable workflows it uses at a branch or tag, which can change before the corpus runs. Several entries also download tools or scripts at run time. Each case is noted in `requirements.other`.
- **Time-dependent results.** A few entries check dates or vulnerability databases, so their result can change between runs.
- **A single reader.** Every workflow was read once. The review of this selection is the second reading.
- **Harvest date.** Repositories, defaults and runner images change. The harvest is a snapshot of 2026-12-13; a new harvest is a new corpus version.
