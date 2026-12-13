# Complaint census of local GitHub Actions runners

This census counts what users complain about when they run GitHub Actions workflows locally, so that Hotstage can set its priorities from evidence. It replaces the problem inventory in the project plan, which came from a qualitative read of a few threads.

- **Data:** [data/census](../../data/census/), metadata and classifications only.
- **Tooling and how to re-run it:** [tools/census](../../tools/census/).
- **Full tables and the review sample:** [complaint-census-results.md](complaint-census-results.md), generated from the data.

Collected on 2026-12-13, for items created before that date.

## Summary

- 2,470 items were collected from seven issue trackers and Hacker News. 833 were filtered out as not complaints, and **1,637 were classified**.
- **Environment drift is first on every measure**, all time and in the last 24 months: tools, versions and users in the local job environment that differ from GitHub's runner, and local results people don't trust.
- **Gaps from re-implementing the runner are the largest group.** Action runtime, expressions and contexts, step and job semantics, workflow parsing, reusable workflows and composite actions, event payloads and matrices together make up 32% of classified items.
- Two categories that weren't among the hypotheses rank in the top five: **the tool's own CLI and error messages**, and **workspace and checkout handling**.
- Several hypotheses have little support in the data. These are speed on Apple Silicon, matrix port collisions, permissions, concurrency, timeouts and environments being ignored, environment-scoped secrets, and `!env.ACT` guards. Each has a dozen items or fewer.
- **Artifacts and cache** is rising in act's tracker. On Hacker News, most complaints are that workflows can't be run locally at all (**push and wait**), or that local runs can't be trusted.

## Questions and hypotheses

The census tested these hypotheses from the project plan, without assuming them: environment drift and distrust of green runs; setup pain and large images; speed, especially on Apple Silicon; macOS and Windows jobs; Podman and other container engines; service containers and networking; matrix port collisions; permissions, concurrency, timeouts and environments being ignored; environment-scoped secrets; artifacts and cache; OIDC and cloud auth; reusable workflows and composite actions; expressions and contexts; event payloads; and `if: ${{ !env.ACT }}` guards.

Each hypothesis has a category in the [taxonomy](../../tools/census/taxonomy.csv). A short pilot read of titles before classification added 14 more categories, which are marked `emerged` in the taxonomy. One of them, `push-and-wait`, was added for Hacker News comments that complain about having no local run at all.

## Sources

| Source | Why it is included | Issues or items | Created |
| --- | --- | ---: | --- |
| [nektos/act](https://github.com/nektos/act) | The most used local runner | 1,369 | 2019-01 to 2026-12 |
| [actions-oss/act-cli](https://github.com/actions-oss/act-cli) | Fork of act. Low activity: last push 2026-03-01 | 22 | 2025-01 to 2025-12 |
| [gitea.com/gitea/act](https://gitea.com/gitea/act) | Gitea's fork of act. Its API was reachable | 31 | 2022-12 to 2026-04 |
| [ChristopherHX/github-act-runner](https://github.com/ChristopherHX/github-act-runner) | Self-hosted runner built on act's executor | 86 | 2021-06 to 2026-12 |
| [ChristopherHX/runner.server](https://github.com/ChristopherHX/runner.server) | Local Actions server that runs the official runner | 231 | 2021-03 to 2026-12 |
| [catthehacker/docker_images](https://github.com/catthehacker/docker_images) | The runner images most act users pull | 78 | 2021-02 to 2026-11 |
| [bahdotsh/wrkflw](https://github.com/bahdotsh/wrkflw) | Newer local runner, the most starred after act | 52 | 2025-03 to 2026-12 |
| Hacker News, via the [Algolia HN Search API](https://hn.algolia.com/api) | Discussion outside the trackers | 601 (82 stories, 519 comments) | 2014-06 to 2026-12 |

Every issue of each repository was collected, open and closed; pull requests were not. Hacker News items were found with seven queries for `nektos`, `"github actions" locally`, `act "github actions"` and `run "actions locally"`, over stories and comments, with typo tolerance off. Every query and request is listed in [sources.json](../../tools/census/sources.json) and [queries.csv](../../data/census/queries.csv).

**Checked and left out:**

- **Other forks of act.** The most starred forks have under ten stars, and most have issues turned off.
- **GitHub Community discussions.** GitHub's discussion search returned results that didn't match the queries (for example, nothing relevant for `nektos` in `community/community`), so it couldn't be queried reliably.
- **Forgejo's runner.** It is reachable, but other forges' dialects are outside Hotstage's core scope ([charter](../../CHARTER.md#non-goals)). Gitea's fork of act is included because the unit brief asked for it.

## Method

### Collection

[collect.py](../../tools/census/collect.py) reads the issues through GitHub's GraphQL API and the Gitea API, and searches Hacker News through Algolia. It stores metadata only: source, id, URL, title (issues and stories), state, close reason, dates, labels, reaction and comment counts, and HN points. It stores no usernames, email addresses or text. A full run takes about 30 seconds and makes about 60 requests.

### Filtering and classification

Each item was read, from its title, labels, state and the first 1,500 characters of its text, and classified against the taxonomy by the written rules in [classifying.md](../../tools/census/classifying.md). Nothing was classified by keyword. The 2,470 items were read in 14 batches of up to 180, each from the same rules.

Each item is either **excluded**, with a reason, or **classified**, with one primary category, up to three secondary categories, an ambiguity flag and a one-line paraphrase. The paraphrases are written for the census, not quoted. [classify.py](../../tools/census/classify.py) rejects any paraphrase that contains an `@` or repeats eight or more words of the item's text.

Duplicates are items labelled or closed as duplicates, or the same post repeated. Separate reports of the same problem are kept, because how often a problem is reported is part of the evidence. A first pass in some batches also dropped such repeats. They were restored under the stricter rule before the analysis: of 58 such items, 54 are now classified.

### Measures

Every ranking shows four measures for each category's primary items: the number of items, total reactions, total comments, and a weighted score. Only primary categories count, so each item counts once. The column "With secondary" shows how many items mention the category at all.

**Weighted score** = sum over items of **1 + ln(1 + reactions) + 0.5 × ln(1 + comments)**.

For an issue, reactions are its reactions (all emoji) and comments its comment count. For an HN story they are its points and comment count. An HN comment has neither, so it scores 1. The logarithms stop one popular issue from outweighing many smaller ones, while still giving weight to what many people care about. Comments weigh half as much as reactions, because long threads often come from debugging rather than from demand.

The **last 24 months** are items created on or after 2024-12-13. A category is **rising** if its share of items in the last 24 months is at least 1.25 times its share before then, and **falling** if it is at most 0.8 times. Only categories with at least five items in the last 24 months are marked.

## Counts

| Source | Collected | Excluded | Classified |
| --- | ---: | ---: | ---: |
| nektos/act | 1,369 | 175 | 1,194 |
| gitea.com/gitea/act | 31 | 9 | 22 |
| actions-oss/act-cli | 22 | 9 | 13 |
| ChristopherHX/runner.server | 231 | 157 | 74 |
| ChristopherHX/github-act-runner | 86 | 13 | 73 |
| catthehacker/docker_images | 78 | 4 | 74 |
| bahdotsh/wrkflw | 52 | 8 | 44 |
| Hacker News | 601 | 458 | 143 |
| **Total** | **2,470** | **833** | **1,637** |

Reasons for exclusion: not a complaint 229 (mostly HN recommendations and mentions), off topic 222 (HN), other CI dialect 133 (Azure Pipelines items in runner.server), project housekeeping 95, duplicate 54, feature unrelated to fidelity 53, usage question 21, too little information 18, spam 8.

## Results

Ranked by weighted score. The number in brackets after each measure is the category's rank by that measure. Reactions include HN points (7 in all). The same tables, with the ambiguous counts and the breakdown by source, are in [complaint-census-results.md](complaint-census-results.md).

### All time (1,637 items)

| Rank | Category | Items (rank) | Share | With secondary | Reactions (rank) | Comments (rank) | Score |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Environment drift (`env-drift`) | 241 (1) | 14.7% | 315 | 441 (1) | 862 (1) | 492.1 |
| 2 | Action resolution and runtime (`action-runtime`) | 123 (3) | 7.5% | 199 | 307 (2) | 656 (2) | 289.3 |
| 3 | CLI configuration and output (`cli-ux`) | 130 (2) | 7.9% | 205 | 163 (9) | 278 (7) | 243.5 |
| 4 | Expressions and contexts (`expressions-contexts`) | 109 (4) | 6.7% | 179 | 110 (14) | 319 (4) | 207.3 |
| 5 | Workspace checkout and files (`workspace-files`) | 83 (5) | 5.1% | 127 | 132 (12) | 335 (3) | 180.8 |
| 6 | Reusable workflows and composite actions (`reusable-composite`) | 67 (10) | 4.1% | 93 | 227 (5) | 253 (11) | 155.5 |
| 7 | Setup and images (`setup-images`) | 73 (7) | 4.5% | 114 | 155 (11) | 257 (9) | 153.9 |
| 8 | Step and job semantics (`runner-semantics`) | 72 (8) | 4.4% | 120 | 210 (6) | 256 (10) | 150.9 |
| 9 | Container engines and daemon (`container-engines`) | 63 (11) | 3.8% | 99 | 186 (7) | 309 (5) | 148.7 |
| 10 | Workflow parsing and validation (`workflow-parsing`) | 71 (9) | 4.3% | 103 | 301 (3) | 241 (12) | 140.5 |
| 11 | Artifacts and cache (`artifacts-cache`) | 58 (12) | 3.5% | 74 | 295 (4) | 287 (6) | 137.6 |
| 12 | Crashes and hangs (`stability`) | 56 (13) | 3.4% | 123 | 31 (22) | 259 (8) | 113.1 |
| 13 | Event payloads and triggers (`event-payloads`) | 44 (14) | 2.7% | 78 | 63 (16) | 145 (18) | 94.3 |
| 14 | Matrix and strategy (`matrix-strategy`) | 35 (18) | 2.1% | 58 | 162 (10) | 152 (17) | 85.7 |
| 15 | Service containers and networking (`services-networking`) | 42 (15) | 2.6% | 77 | 168 (8) | 174 (15) | 85.1 |
| 16 | No way to run locally (`push-and-wait`) | 76 (6) | 4.6% | 89 | 7 (27) | 6 (30) | 81.0 |
| 17 | Secrets and variables (`secrets-vars`) | 40 (16) | 2.4% | 62 | 62 (17) | 162 (16) | 77.8 |
| 18 | Docker inside jobs (`docker-in-job`) | 36 (17) | 2.2% | 58 | 60 (19) | 125 (20) | 77.2 |
| 19 | Tool on a macOS or Windows host (`host-os`) | 32 (20) | 2.0% | 89 | 61 (18) | 192 (13) | 75.3 |
| 20 | CPU architecture (`cpu-arch`) | 34 (19) | 2.1% | 71 | 29 (23) | 119 (21) | 66.9 |
| 21 | Self-hosted runner service (`runner-service`) | 32 (21) | 2.0% | 51 | 13 (24) | 131 (19) | 56.2 |
| 22 | macOS and Windows jobs (`os-jobs`) | 25 (22) | 1.5% | 41 | 114 (13) | 178 (14) | 56.0 |
| 23 | GitHub token and API access (`tokens-api`) | 23 (23) | 1.4% | 47 | 46 (20) | 77 (22) | 51.4 |
| 24 | Debugging and inspection (`debugging`) | 15 (25) | 0.9% | 35 | 31 (21) | 46 (23) | 31.5 |
| 25 | OIDC and cloud auth (`oidc-auth`) | 9 (28) | 0.5% | 12 | 66 (15) | 32 (26) | 25.8 |
| 26 | Speed and resource use (`performance`) | 16 (24) | 1.0% | 35 | 5 (29) | 31 (27) | 24.7 |
| 27 | Permissions concurrency timeouts environments (`workflow-controls`) | 11 (26) | 0.7% | 22 | 12 (25) | 22 (28) | 18.6 |
| 28 | Workflow changes for local runs (`act-guards`) | 10 (27) | 0.6% | 17 | 5 (28) | 33 (24) | 18.4 |
| 29 | Other forges (`forge-compat`) | 7 (29) | 0.4% | 32 | 1 (30) | 32 (25) | 11.9 |
| 30 | Other (`other`) | 4 (30) | 0.2% | 4 | 9 (26) | 17 (29) | 9.9 |

### Last 24 months (331 items)

| Rank | Category | Items (rank) | Share | With secondary | Reactions (rank) | Comments (rank) | Score |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Environment drift (`env-drift`) | 46 (1) | 13.9% | 66 | 34 (2) | 50 (2) | 66.6 |
| 2 | Action resolution and runtime (`action-runtime`) | 23 (4) | 6.9% | 37 | 78 (1) | 83 (1) | 55.1 |
| 3 | CLI configuration and output (`cli-ux`) | 25 (3) | 7.6% | 41 | 7 (11) | 38 (5) | 37.6 |
| 4 | Workflow parsing and validation (`workflow-parsing`) | 19 (5) | 5.7% | 29 | 13 (7) | 41 (4) | 35.0 |
| 5 | Artifacts and cache (`artifacts-cache`) | 18 (6) | 5.4% | 22 | 24 (3) | 35 (6) | 34.8 |
| 6 | No way to run locally (`push-and-wait`) | 30 (2) | 9.1% | 36 | 5 (13) | 2 (28) | 32.9 |
| 7 | Expressions and contexts (`expressions-contexts`) | 17 (7) | 5.1% | 26 | 6 (12) | 25 (12) | 25.8 |
| 8 | Container engines and daemon (`container-engines`) | 14 (8) | 4.2% | 22 | 19 (4) | 33 (7) | 25.0 |
| 9 | Setup and images (`setup-images`) | 13 (9) | 3.9% | 23 | 11 (9) | 32 (9) | 24.8 |
| 10 | Crashes and hangs (`stability`) | 12 (11) | 3.6% | 23 | 5 (14) | 49 (3) | 22.5 |
| 11 | Reusable workflows and composite actions (`reusable-composite`) | 12 (10) | 3.6% | 15 | 8 (10) | 20 (16) | 21.5 |
| 12 | Step and job semantics (`runner-semantics`) | 11 (12) | 3.3% | 24 | 14 (6) | 13 (21) | 18.7 |
| 13 | Docker inside jobs (`docker-in-job`) | 8 (15) | 2.4% | 14 | 14 (5) | 20 (15) | 17.7 |
| 14 | Service containers and networking (`services-networking`) | 11 (13) | 3.3% | 25 | 0 (27) | 32 (8) | 17.5 |
| 15 | CPU architecture (`cpu-arch`) | 10 (14) | 3.0% | 17 | 4 (15) | 20 (14) | 16.5 |
| 16 | Workspace checkout and files (`workspace-files`) | 6 (21) | 1.8% | 14 | 12 (8) | 12 (22) | 14.3 |
| 17 | macOS and Windows jobs (`os-jobs`) | 8 (16) | 2.4% | 13 | 3 (17) | 24 (13) | 14.2 |
| 18 | Speed and resource use (`performance`) | 7 (17) | 2.1% | 11 | 2 (18) | 13 (20) | 11.0 |
| 19 | Other forges (`forge-compat`) | 6 (19) | 1.8% | 13 | 1 (19) | 29 (10) | 10.2 |
| 20 | Secrets and variables (`secrets-vars`) | 7 (18) | 2.1% | 13 | 0 (26) | 14 (18) | 10.1 |
| 21 | Matrix and strategy (`matrix-strategy`) | 6 (20) | 1.8% | 10 | 0 (23) | 18 (17) | 9.7 |
| 22 | Tool on a macOS or Windows host (`host-os`) | 5 (22) | 1.5% | 16 | 0 (22) | 27 (11) | 9.2 |
| 23 | Debugging and inspection (`debugging`) | 4 (23) | 1.2% | 16 | 3 (16) | 5 (26) | 7.2 |
| 24 | Self-hosted runner service (`runner-service`) | 4 (24) | 1.2% | 8 | 1 (20) | 9 (23) | 6.7 |
| 25 | GitHub token and API access (`tokens-api`) | 4 (25) | 1.2% | 10 | 0 (28) | 7 (25) | 5.8 |
| 26 | Event payloads and triggers (`event-payloads`) | 2 (26) | 0.6% | 7 | 0 (21) | 7 (24) | 3.5 |
| 27 | OIDC and cloud auth (`oidc-auth`) | 1 (27) | 0.3% | 1 | 0 (24) | 13 (19) | 2.3 |
| 28 | Other (`other`) | 1 (28) | 0.3% | 1 | 0 (25) | 5 (27) | 1.9 |
| 29 | Permissions concurrency timeouts environments (`workflow-controls`) | 1 (29) | 0.3% | 4 | 0 (29) | 2 (29) | 1.5 |

### Rising and falling

Across all sources, these are rising: `push-and-wait`, `artifacts-cache`, `workflow-parsing`, `services-networking`, `cpu-arch`, `os-jobs`, `performance` and `forge-compat`. These are falling: `workspace-files`, `expressions-contexts`, `runner-semantics` and `host-os`. Two cautions apply:

- **Source mix.** Most classified HN items are from 2023 or later, and HN contributes almost all of `push-and-wait`. Its rise reflects the sources as much as a trend. In GitHub issues alone, the clearest rises are `artifacts-cache` (3.1% to 5.9% of items), `workflow-parsing` (4.2% to 7.0%) and `services-networking` (2.5% to 4.1%). `env-drift` falls from 14.1% to 10.0%.
- **Small numbers.** Only 331 classified items are from the last 24 months, against 1,306 before. act's tracker gets far fewer new issues than in 2020 to 2023. `performance`, `os-jobs` and `forge-compat` have under ten items each in the window.

Falling categories are likely ones act has since improved: workspace copying, many expression functions, and job outputs. Recent artifact complaints come after upload-artifact v4 and later changed the artifact protocol (for example [nektos/act#6114](https://github.com/nektos/act/issues/6114)).

## Hypotheses compared with the data

| Hypothesis | What the data shows | Verdict |
| --- | --- | --- |
| Environment drift, distrust of green runs | First on every measure, in both windows: 241 items, 441 reactions. Missing sudo ([nektos/act#107](https://github.com/nektos/act/issues/107)), setup actions that fail in the image ([nektos/act#251](https://github.com/nektos/act/issues/251)), an image tag behind GitHub's ([catthehacker/docker_images#142](https://github.com/catthehacker/docker_images/issues/142)) | Supported, strongly |
| Setup pain, large images | 73 items, ranked 7th. Missing runner images for new Ubuntu releases ([nektos/act#2329](https://github.com/nektos/act/issues/2329)), first-run image choice ([nektos/act#2219](https://github.com/nektos/act/issues/2219)). Image size itself appears in only about 15 paraphrases | Supported, moderately |
| Speed, especially on Apple Silicon | `performance` has 16 items (1.0%). Apple Silicon appears in 37 paraphrases, but mostly as failures (`cpu-arch`, 34 items), not slowness ([nektos/act#2445](https://github.com/nektos/act/issues/2445)) | Weak for speed; Apple Silicon is a compatibility problem |
| macOS and Windows jobs | 25 items, but [nektos/act#97](https://github.com/nektos/act/issues/97) (host mode for macOS and Windows) is one of the most reacted issues (95). Rising | Supported by demand, not by volume |
| Podman and other engines | `container-engines` has 63 items. Podman appears in 14, with one heavily reacted request ([nektos/act#303](https://github.com/nektos/act/issues/303), 61) | Supported, moderately |
| Service containers and networking | 42 items. Missing services was the second most reacted issue ([nektos/act#173](https://github.com/nektos/act/issues/173), 130). Rising in GitHub issues | Supported |
| Matrix port collisions | Two paraphrases mention port collisions. Matrix complaints (35) are about dynamic matrices built with fromJSON ([nektos/act#540](https://github.com/nektos/act/issues/540)) and running one combination ([nektos/act#114](https://github.com/nektos/act/issues/114)) | Not supported as stated |
| Permissions, concurrency, timeouts, environments ignored | 11 items, one of them in the last 24 months. Ignored environments ([nektos/act#1714](https://github.com/nektos/act/issues/1714)), ignored step timeouts ([ChristopherHX/github-act-runner#106](https://github.com/ChristopherHX/github-act-runner/issues/106)) | Weak |
| Environment-scoped secrets | One clear item, nektos/act#1714 above (12 reactions). `secrets-vars` has 40 items, led by the vars context ([nektos/act#1558](https://github.com/nektos/act/issues/1558)) | Weak |
| Artifacts and cache | 58 items with 295 reactions, 4th by reactions all time. Rising. No cache server URL ([nektos/act#329](https://github.com/nektos/act/issues/329)), no artifact support ([nektos/act#169](https://github.com/nektos/act/issues/169)) | Supported, and rising |
| OIDC and cloud auth | Only 9 items, but 66 reactions, the most per item of any category. Workload identity ([nektos/act#2262](https://github.com/nektos/act/issues/2262)), AWS role assumption ([nektos/act#2286](https://github.com/nektos/act/issues/2286)) | Few reports, high demand |
| Reusable workflows, composite actions | 67 items, 227 reactions, spread evenly from 2021 to 2024. The most reacted are early requests for support ([nektos/act#339](https://github.com/nektos/act/issues/339), [nektos/act#826](https://github.com/nektos/act/issues/826)); later items are edge cases | Supported; steady |
| Expressions and contexts | 109 items, 4th all time ([nektos/act#104](https://github.com/nektos/act/issues/104), [nektos/act#192](https://github.com/nektos/act/issues/192)). Falling | Supported |
| Event payloads | 44 items, 42 of them from before the last 24 months | Supported historically; fading |
| `!env.ACT` guards | `act-guards` has 10 items, with 7 more as secondary. The guard rejected by GitHub ([nektos/act#720](https://github.com/nektos/act/issues/720)) and how to skip jobs ([nektos/act#2115](https://github.com/nektos/act/issues/2115)) | Weak as a complaint |

## What was surprising

1. **Re-implementation gaps lead, not infrastructure.** The single biggest group of complaints is about act behaving differently from GitHub's runner in the runner's own logic: actions, expressions, outputs, parsing and reusable workflows. This group makes up 32% of items, and 27% in the last 24 months. Each of these categories alone ranks below environment drift, so a per-hypothesis view hides how large the group is.
2. **The CLI and its errors matter.** `cli-ux` ranks 2nd by items and 3rd by score, for example an error about images when Docker isn't running ([nektos/act#168](https://github.com/nektos/act/issues/168)). Unclear failures make every other gap harder to diagnose.
3. **Workspace and checkout were not hypothesised, and rank 5th.** Examples: checkout fetching from GitHub instead of using the local tree ([nektos/act#678](https://github.com/nektos/act/issues/678)), and slow copying of large repositories ([nektos/act#2044](https://github.com/nektos/act/issues/2044)). This category is falling as act improved.
4. **Speed is rarely the complaint.** Even on Apple Silicon, users report things that fail, not things that are slow.
5. **Silent settings draw few complaints.** Permissions, concurrency, timeouts and environments are rarely reported, though act ignores some of them. The likely reason is that a setting that is silently ignored doesn't break a run. These gaps need to be measured by conformance tests; complaints won't reveal them.
6. **Hacker News is about trust, not features.** Of 143 classified HN items, 75 say workflows can't be run locally at all, and 41 doubt that local results match GitHub. Only 27 name a specific gap.

## How the top categories map to the plan

The project plan isn't in this repository, so this table maps each top category to the parts of the [charter](../../CHARTER.md) that address it. Those parts are the principles and scope that the plan's phases build. Mapping them to phase numbers is left to the plan's owner.

| Category | Charter principle or scope | What it implies |
| --- | --- | --- |
| Environment drift | Principle 1 (official runner), principle 2 (fresh VM per job), full-fidelity mode, nightly drift detection, fidelity report | The full image in a VM is the direct answer. The fidelity report should name image differences explicitly |
| Action runtime, expressions, step semantics, parsing, reusable and composite, event payloads, matrix | Principle 1 (official runner); "build only the parts GitHub doesn't publish"; principle 3 (measured parity) | Running the official runner removes most of this group. What remains is the orchestration Hotstage must build: the job graph, matrix expansion, reusable workflow expansion and event payloads. The conformance corpus (P0-10, P0-11) should weight these |
| CLI and error messages | Principle 4 (fidelity report); debugging tools in scope | Clear errors and a report of what was emulated are a feature, not polish |
| Workspace and checkout | Principle 2 (VM per job) | Decide how the working tree gets into the VM, and match actions/checkout behaviour |
| Artifacts and cache | Scope: artifacts, cache | Local services must follow GitHub's current protocols. Protocol changes (artifacts v4) are a drift risk |
| Setup and images | Modes (fast and full fidelity), image builder | Image currency for new Ubuntu releases, and an easy first run |
| Container engines | Principle 2 | VMs reduce the dependence on the host's Docker, but service containers still need an engine inside the VM |
| Services, networking, matrix | Principle 2 | One VM per job removes collisions between jobs. Service containers are in scope |
| macOS and Windows jobs | Scope; hard limits | Strong demand per item, as in nektos/act#97 |
| OIDC | Hard limits: local OIDC issuer, hybrid mode | Few reports, high demand per report |
| No way to run locally | Mission | Confirms the problem Hotstage exists to solve |

## Quality check

[complaint-census-results.md](complaint-census-results.md#review-sample) lists a random sample of 60 classified items, with their categories and paraphrases, for review. They were drawn with Python's `random.Random(20261213).sample()` from the classified items sorted by source and id. Corrections will be made in a follow-up.

**Confidence.** The order of the top categories is fairly robust. Environment drift leads on every measure, and the re-implementation group is large under any reasonable reassignment. The exact rank of neighbouring categories with similar scores is not robust: from about 5th to 15th, a few reassignments could reorder them. 32% of classified items are marked ambiguous: 29% of GitHub issues and 62% of HN items.

**Main sources of error:**

- **Boundary cases between categories.** Examples: env-drift against setup-images or action-runtime (a missing Node version), runner-semantics against expressions-contexts (the needs context), cli-ux against an excluded cosmetic request.
- **Shortened text.** Only the first 1,500 characters were read, and act's bug-report template often fills them with version information. Some items were classified from the title alone and marked ambiguous.
- **Comments not read.** A resolution or root cause stated later in a thread is missed.
- **Consistency between batches.** The batches were classified separately from the same rules. The duplicate rule was applied differently at first and was corrected. Vague HN complaints were split between env-drift and push-and-wait in different batches.

## Limitations

- **Sampling.** The census counts people who report problems in public. It covers act and a few related projects, so complaints are shaped by act's design: someone who left act after the first failure never filed an issue.
- **Bias toward GitHub users.** Issue trackers favour people with GitHub accounts who file issues in English. Hacker News adds another narrow audience. No survey, chat or forum data was used.
- **Closed as stale.** 425 classified act issues carry the `stale` label, and 288 were closed as not planned. They are counted as complaints, because closing an issue as stale doesn't mean it was solved. Some were in fact fixed later, so all-time counts overstate today's gaps.
- **HN selection.** HN items were found by keyword search, which misses discussions that don't use the search terms, and the word "act" is ambiguous. 222 HN hits were off topic, and HN comments have no score, so each counts the same.
- **Time.** act's tracker was busiest from 2020 to 2023, so all-time results lean towards problems act has since fixed. The 24-month view is closer to today, but small.
- **Measures change.** Reactions and comments keep changing after collection, and issues can be deleted or transferred. Re-running the collection with the same cut-off gives slightly different counts.
- **Reactions.** Reactions count all emoji, not only approval, and Gitea reactions are counted the same way as GitHub's.

## Re-running the census

Follow [tools/census/README.md](../../tools/census/README.md): collect, classify the new items, check, analyse. Existing classifications are kept, so a new collection only needs the new items read.
