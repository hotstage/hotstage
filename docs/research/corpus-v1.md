# Conformance corpus v1

Corpus v1 is the first full set of entries in the [conformance corpus](../../corpus/README.md): the yardstick for Hotstage's parity score. Later work will run every entry on GitHub, in a reference organisation, and locally, and compare the results. So each entry must be real, representative, safe to run, legally clean, and weighted towards what users complain about, as measured by the [complaint census](complaint-census.md).

This document sets out the selection criteria and the coverage targets, written before the harvest, and then the method and results of the harvest that followed them.

- **Criteria and targets set:** 2026-12-13, before any candidate was collected.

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

The harvest method and its results will be added here once the harvest has run.
