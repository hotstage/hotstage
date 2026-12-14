# The reference organisation

Hotstage measures its parity with GitHub Actions by running the workflows of the [conformance corpus](../corpus/README.md) on GitHub and locally, and comparing the results ([parity specification](parity/README.md)). The runs on GitHub, the *reference runs*, happen in a separate organisation, [`hotstage-reference`](https://github.com/hotstage-reference), set up in unit P0-14.

- **Purpose:** reference runs only. The organisation is separate from `hotstage`, so that any action GitHub takes against it can't affect the main project. It holds nothing but its profile, the smoke test and, later, corpus forks, because GitHub's concurrency limit is shared by all of an organisation's repositories.
- **Owner:** `thomasbernier97`.
- **Plan:** GitHub Free for organisations, with no payment method.
- **Repositories:** [`.github`](https://github.com/hotstage-reference/.github), the organisation's profile, which states its purpose, how to ask for a fork to be removed, and that Hotstage isn't affiliated with GitHub; and [`smoke`](https://github.com/hotstage-reference/smoke), the smoke test below. Corpus forks come later (units P1-13 and P3-03).

How reference runs are prepared, run and kept safe is in [Running the comparison](parity/runs.md). This page records the organisation itself: its settings, the rules for using it, its capacity, and the smoke test that checked it.

## Rules for using it

1. **Public forks only.** Each corpus entry runs in a public fork of its upstream repository, never in a copy, as legal research R03 recommends. Every repository in the organisation stays public: standard runners are free only in public repositories, and private repositories get smaller Linux and Windows runners (2 vCPU and 8 GB instead of 4 vCPU and 16 GB), which would change what parity is measured against.
2. **Record the source licence** of every fork, and keep it in the fork.
3. **GitHub-hosted standard runners only.** No larger runners, which are billed even in public repositories; no self-hosted runners; and no third-party runner services or apps, such as Depot.
4. **No payment method.** Without one, GitHub blocks paid usage instead of billing it, so a mistake can't cost money. Never add one.
5. **Low volume, on a schedule.** Until GitHub (unit P0-16) or counsel (unit P1-11) answers the questions on reference runs, the organisation runs only the R05 pilot. After that, it runs one cycle with 3 runs per entry for each Hotstage release, and a weekly cycle with 1 run per entry as a drift sentinel. There are never nightly reference runs. [Reference run volume](parity/runs.md#reference-run-volume) gives the counts.
6. **Nothing else lives here.** No organisation secrets or variables, no self-hosted runners or runner groups, and no GitHub Apps or webhooks except the reference collector's (unit P3-03).
7. **Settings stay as recorded below.** A change to them is made through a pull request to this page.

## Settings

Set on 2026-12-14 (UTC) through the REST API, with Thomas's `gh` token (scopes `admin:org`, `repo` and `workflow`). "Before" is the value GitHub gave the new organisation. The endpoints are documented in [GitHub Actions permissions](https://docs.github.com/en/rest/actions/permissions), [Organizations](https://docs.github.com/en/rest/orgs/orgs) and [Code security configurations](https://docs.github.com/en/rest/code-security/configurations), checked on 2026-12-13.

| Setting | Endpoint and field | Before | After |
| --- | --- | --- | --- |
| Repositories that may use Actions | `PUT /orgs/{org}/actions/permissions`, `enabled_repositories` | `all` | `all` |
| Actions and reusable workflows allowed | same, `allowed_actions` | `all` | `all` |
| Actions must be pinned to a full SHA | same, `sha_pinning_required` | `false` | `false` |
| Default `GITHUB_TOKEN` permissions | `PUT /orgs/{org}/actions/permissions/workflow`, `default_workflow_permissions` | `read` | `read` |
| Actions may create or approve pull requests | same, `can_approve_pull_request_reviews` | `false` | `false` |
| Approval for workflows from fork pull requests | `PUT /orgs/{org}/actions/permissions/fork-pr-contributor-approval`, `approval_policy` | `first_time_contributors` | `all_external_contributors` |
| Artifact and log retention | `PUT /orgs/{org}/actions/permissions/artifact-and-log-retention`, `days` | 90 days | 30 days |
| Cache retention | No organisation setting; unused entries are removed after 7 days | default | default |
| Base permission for members | `PATCH /orgs/{org}`, `default_repository_permission` | `read` | `read` |
| Members may create public repositories | same, `members_can_create_public_repositories` | `true` | `true` |
| Members may create private repositories | same, `members_can_create_private_repositories` | `true` | `false` |
| Members may create internal repositories | same, `members_can_create_internal_repositories` | `false` | `false` |
| Security configuration applied to new repositories | `GET /orgs/{org}/code-security/configurations/defaults` | none | none |
| Per-feature defaults for new repositories (closing down) | `PATCH /orgs/{org}`, `*_enabled_for_new_repositories` | all `false` | all `false` |
| Description | `PATCH /orgs/{org}`, `description` | empty | Reference runs for measuring Hotstage's parity with GitHub Actions |
| Website | same, `blog` | empty | `https://hotstage.dev` |
| Organisation secrets and variables | `GET /orgs/{org}/actions/secrets`, `.../variables` | none | none |
| Self-hosted runners | `GET /orgs/{org}/actions/runners` | none | none |
| Runner groups | `GET /orgs/{org}/actions/runner-groups` | `Default` only | `Default` only |
| Two-factor authentication required | Organisation settings, in the browser | no | no, pending (see below) |

Notes:

- **Fork pull request approval.** `all_external_contributors` is the strictest of the three values: every pull request from a fork by someone outside the organisation waits for approval before its workflows run.
- **Retention.** GitHub's [retention settings](https://docs.github.com/en/organizations/managing-organization-settings/configuring-the-retention-period-for-github-actions-artifacts-and-logs-in-your-organization) allow 1 to 90 days in public repositories (the API reports `maximum_allowed_days: 400`, the limit for private repositories). From 1 October 2026 the setting also applies to checks, workflow runs and commit statuses. Thirty days is enough, because the collector keeps each run's raw observations in the baseline when the run completes ([Baselines](parity/baselines.md#what-a-baseline-holds)).
- **Private repositories.** With private repositories turned off, GitHub reports `members_allowed_repository_creation_type: public`. Only the owner can still create a private repository, and must not.
- **Defaults that start runs.** Three features run as GitHub Actions jobs in a repository and so could start runs in a fork: code scanning default setup, Dependabot version and security updates (which run on Actions even where Actions is disabled), and automatic dependency submission. The organisation applies no security configuration to new repositories, so none of them is turned on by default; the built-in "GitHub recommended" configuration exists, and includes code scanning default setup, but isn't applied. Features that start no runs (Dependabot alerts, the dependency graph, secret scanning) are left as GitHub sets them. On the two new repositories, Dependabot alerts are on, and code scanning default setup, Dependabot security updates and secret scanning are off.
- **Runner groups.** `Default` is GitHub's built-in group. It holds no runners, can't be deleted, and doesn't allow public repositories.

## Capacity

From GitHub's [Actions limits](https://docs.github.com/en/actions/reference/limits) and [REST API rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api), checked on 2026-12-13. GitHub says these limits may change; check them again before relying on them.

| Limit | Value on GitHub Free |
| --- | --- |
| Concurrent jobs on standard GitHub-hosted runners, per organisation | 20, of which at most 5 macOS |
| Execution time per job | 6 hours |
| Workflow run time, including waits | 35 days |
| Events that trigger workflows | 1,500 per 10 seconds per repository |
| Workflow runs queued | 500 per 10 seconds |
| Content-creating REST requests (secondary limit; includes actions in the web interface) | 80 a minute and 500 an hour; some endpoints are lower |
| REST points (secondary limit): 1 for most reads, 5 for most writes | 900 a minute |
| Concurrent REST and GraphQL requests | 100 |
| Requests per hour (primary limit) | 5,000 for a user token; 5,000 to 12,500 for a GitHub App installation |

**Pacing.** GitHub's [best practices](https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api) ask clients to make mutating requests one at a time, at least one second apart. A suite cycle creates content for every run: pushes, branches, pull requests and dispatches. GitHub doesn't say whether a workflow dispatch counts as content-creating, so the collector must assume it does, and stay under 500 such requests an hour. Research run R06 estimates that a cycle with 3 runs per entry takes about 7.6 hours at these limits.

**Cost.** GitHub's [Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions) page, checked on 2026-12-13, says standard GitHub-hosted runners in public repositories are free and don't reduce the included usage, that larger runners are billed in public repositories and need a payment method, and that without a payment method "usage is blocked once you consume the included compute usage".

## Smoke test

On 2026-12-14 (UTC), before any corpus repository existed, the [`smoke`](https://github.com/hotstage-reference/smoke) repository ran a workflow, [`smoke.yml`](https://github.com/hotstage-reference/smoke/blob/1a9e16800143a865e0955028136451f02bfd030b/.github/workflows/smoke.yml), to check that the organisation can run jobs on all three operating systems, and to settle two questions research run R05 left open. The workflow is triggered only by `workflow_dispatch`, sets `permissions: {}`, uses no actions, and has three jobs, on `ubuntu-latest`, `windows-latest` and `macos-latest`, each with two `run:` steps that print the operating system, `ImageOS`, `ImageVersion` and `RUNNER_ENVIRONMENT`.

It was dispatched exactly twice, through `POST /repos/{owner}/{repo}/actions/workflows/{workflow_id}/dispatches` ([Create a workflow dispatch event](https://docs.github.com/en/rest/actions/workflows)). Both runs succeeded on the first attempt, so no retry was needed.

### The dispatch response

| | Dispatch 1 | Dispatch 2 |
| --- | --- | --- |
| Time (UTC) | 2026-12-14 02:53:34 | 2026-12-14 02:53:41 |
| `X-GitHub-Api-Version` sent | `2026-03-10` | `2022-11-28` |
| Request body | `{"ref":"main"}` | `{"ref":"main","return_run_details":true}` |
| `X-GitHub-Api-Version-Selected` returned | `2026-03-10` | `2022-11-28` |
| HTTP status | 200 | 200 |
| Run | [49201503632](https://github.com/hotstage-reference/smoke/actions/runs/49201503632) | [49201515095](https://github.com/hotstage-reference/smoke/actions/runs/49201515095) |

Both response bodies have the same three fields. Dispatch 1:

```json
{"workflow_run_id":49201503632,"run_url":"https://api.github.com/repos/hotstage-reference/smoke/actions/runs/49201503632","html_url":"https://github.com/hotstage-reference/smoke/actions/runs/49201503632"}
```

Dispatch 2:

```json
{"workflow_run_id":49201515095,"run_url":"https://api.github.com/repos/hotstage-reference/smoke/actions/runs/49201515095","html_url":"https://github.com/hotstage-reference/smoke/actions/runs/49201515095"}
```

So under `2026-03-10` the endpoint returns 200 with the run's id without being asked, as R05 said; and under `2022-11-28` it does so when the request sends `return_run_details: true`, as R06 and GitHub's changelog said. The two findings don't conflict: they describe different API versions. This matches GitHub's [breaking changes for 2026-03-10](https://docs.github.com/en/rest/about-the-rest-api/breaking-changes), which say the response changed "from `204` to `200` with workflow run details" and that `return_run_details` was removed. A `2022-11-28` request without `return_run_details`, which by that page still answers 204, wasn't sent, to keep to two dispatches.

For the reference collector: pin `2026-03-10`, which it does already ([Units and signals](parity/units-and-signals.md)), and don't send `return_run_details`, which that version no longer has. It then needn't accept 204: a 204 would mean the version header wasn't applied, and is an error, not a run to find by listing.

### Jobs and runners

From `GET /repos/{owner}/{repo}/actions/runs/{run_id}/jobs?filter=all` for run 49201503632:

| Job | `labels` | `runner_name` | `runner_group_name` | Step numbers | Image | `ImageOS` | `ImageVersion` | `RUNNER_ENVIRONMENT` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| linux | `ubuntu-latest` | GitHub Actions 1000000000 | GitHub Actions | 1, 2, 3, 4 | ubuntu-26.04, Ubuntu 26.04.1 LTS, x64 | `ubuntu26` | `20261129.15.1` | `github-hosted` |
| windows | `windows-latest` | GitHub Actions 1000000001 | GitHub Actions | 1, 2, 3, 4 | windows-2025-vs2026, Windows Server 2025 Datacenter, x64 | `win25-vs2026` | `20261207.335.1` | `github-hosted` |
| macos | `macos-latest` | GitHub Actions 1000000002 | GitHub Actions | 1, 2, 3, 4 | macos-26-arm64, macOS 26.7.3, arm64 | `macos26` | `20261207.0551.1` | `github-hosted` |

- **Runner names** are of the form `GitHub Actions <n>`, numbered per run (run 49201515095's jobs got 1000000003 to 1000000005). They name a runner slot, not the machine, and are normalised like every run identity ([N5](parity/normalisation.md#n5-run-identity)).
- **Labels** are the labels the job asked for, not the image it got: `ubuntu-latest` resolved to Ubuntu 26.04, and `windows-latest` to the Windows Server 2025 image with Visual Studio 2026. The image comes only from the log.
- **Step numbers** were 1 to 4 in every job of both runs: `Set up job`, the two `run:` steps, `Complete job`. They weren't sparse, but this workflow has no actions, so no post steps and no skipped steps. Whether numbers are sparse when steps are skipped or have post steps is still open.
- The three jobs of run 49201503632 ran on runner version 2.338.2, and each finished within 3 seconds of starting.

### Log lines

Each job log was downloaded through `GET /repos/{owner}/{repo}/actions/jobs/{job_id}/logs` as soon as the run completed (the download link lasts one minute). In all three logs of run 49201503632:

| Line | Linux | Windows | macOS |
| --- | --- | --- | --- |
| `Current runner version: '2.338.2'` | present | present | present |
| `##[group]Runner Image` group, with `Image:`, `Version:`, `Included Software:` and `Image Release:` | present | present | present |
| `##[group]Runner Image Provisioner` group (agent version, region, cloud) | present | present | present |
| `##[group]Operating System` group | present | present | present |
| `##[group]GITHUB_TOKEN Permissions` group | present (`Metadata: read`) | present | present |
| `Runner name:` | absent | absent | absent |
| `Machine name:` | absent | absent | absent |

The runner name is therefore only available from the job object, as R05 found, and the machine name not at all, except where a step prints the host name (`uname -a` printed `runnervm5g69j` on Linux). A parser that looks for the image group must match `##[group]Runner Image` as the whole line, because `##[group]Runner Image Provisioner` starts the same way.

### Billing

`GET /organizations/hotstage-reference/settings/billing/usage?year=2026&month=12` ([Billing usage](https://docs.github.com/en/rest/billing/usage)) returned 200 with `{"usageItems":[]}` a minute after the runs: no usage of any kind recorded. A minute may be too soon for the runs to appear, so the organisation's billing page should be checked again.

About an hour after the smoke runs, the organisation's billing page listed the runs: 2 minutes each of Linux, Windows and macOS, $0.156 gross, fully discounted, so $0.00 net. As expected for standard runners in public repositories, the minutes are listed but cost nothing.

## Still to do by hand

These need the owner, in the browser:

- Require two-factor authentication for the organisation's members.
- Check the organisation's billing page a day after the smoke test, and confirm it shows no paid usage.
