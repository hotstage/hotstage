# Normalisation

Some differences between a run on GitHub and a run on Hotstage are expected and don't matter to a user: run ids, URLs, machine names, temporary file names, timestamps in logs. This document lists every difference that is ignored and why, the differences that are never ignored, and the rules that rewrite values before they are compared. The rules are written so that tooling can implement them directly.

Two mechanisms work together:

- **Normalisation** (this document) rewrites values that are known to differ, using rules that are the same for every entry.
- **Stability masking** ([Results](results.md#unstable-values)) leaves out any detail value that differs between the reference runs themselves, such as a timestamp or a duration in an output. It needs no rule written in advance, so normalisation doesn't try to cover values that change from run to run on GitHub too.

## Ignored differences

A field that isn't one of the [signals](units-and-signals.md#signals) is never compared. The table lists the differences a reader might expect to count, and why they don't.

| Difference | Where it shows | Why it is ignored | How |
| --- | --- | --- | --- |
| Timing and durations | `created_at`, `run_started_at`, `started_at`, `completed_at` of runs, jobs and steps; queue time; durations | They depend on the machine, its load and GitHub's queue. Hotstage aims to be faster than GitHub, so timing would differ by design | Not read. Timeouts are compared through conclusions, not times |
| The order in which parallel jobs start and finish | Job timestamps | It depends on scheduling and machine speed. Dependencies between jobs are compared through conclusions and outputs | The job set is compared as a set |
| Ids the service assigns | Run id, job and check run ids, check suite id, workflow id, artifact ids, cache ids, runner and runner group ids, repository and owner ids in payloads, node ids | They are unique to each run, and can't be made identical | Not read in metadata. In values, the ids in rule N5's table are replaced with placeholders; the others (cache, runner and runner group ids) are left to stability masking |
| URLs | `url`, `html_url`, `logs_url`, `check_run_url`, `blob_href`, artifact download URLs; the server, API and Actions service URLs a workflow can read | They name the service and the run. Hotstage serves its own API locally | Not read in metadata. In values, the server, API and GraphQL URLs are replaced with placeholders on both sides (rule N8), and so are the Actions service URLs (rule N5) |
| Hostnames and runner names | `runner_name`, `runner_group_name`, the machine name, in metadata and in values | Each run gets a different machine | Not read in metadata. In values, runner and machine names are replaced with placeholders (rule N5) |
| Generated temporary names | The runner's script files (`_temp/<guid>.sh`), file command files, `mktemp` names, macOS per-user temporary folders | They are random on every run, on both sides | Replaced with placeholders (rule N6). The rest of each path is compared |
| Timestamps and formatting in logs | The timestamp before each log line on GitHub; ANSI colour codes; `##[group]` and other markers; line endings; byte order marks | Logs are a source of signals, not a signal: only the values extracted from them are compared | Removed before signals are extracted (rules N1 to N4) |
| The rest of the log text | Progress bars, download speeds, tool banners, debug lines | Too noisy to compare, and what matters reaches a user through conclusions, outputs, annotations, artifacts and summaries | Not compared. Logs are kept for diagnosis |
| Artifact archive details | `size_in_bytes` and `digest` of the zip, the `artifact-digest` output of `actions/upload-artifact` (also of the zip), the zip's entry timestamps, order and compression, `expires_at` | They depend on when and how the archive was packed, not on what the workflow uploaded | The files inside are compared instead |
| Retention and expiry dates | Artifacts, logs, caches | Settings of the service, not behaviour of the workflow | Not read |
| Platform notices | Annotations GitHub adds about its own platform, such as a deprecated Node.js version for actions or a runner label moving to a new image | They describe GitHub's service lifecycle, not the workflow. Hotstage reports its own notices in the fidelity report | Removed from annotations by the [platform notice list](results.md#maintained-lists) |
| Cache internals | Cache ids, sizes, versions, the cache service's URLs | Every run starts with an empty cache ([Running the comparison](runs.md#caches-and-state)); what a workflow sees, such as `cache-hit`, is compared as a step output | Not read |
| Traces of the probe | The probe step and job, their logs and the extra action download | The probe is the same on both sides ([The probe](units-and-signals.md#the-probe)) | Removed before comparison |
| Values masked as secrets | `***` in outputs and messages; job outputs the runner dropped because they may contain a secret | Both sides mask the same registered values | In step and job outputs, one masked class (rule N9); elsewhere compared as `***`. Whether a value is masked still counts |

## Differences that are never ignored

These can look like noise, but a workflow can depend on them, so they are compared as they are:

- **Paths**, other than generated temporary names: the workspace (`/home/runner/work/<repo>/<repo>` on Linux), the home folder, the tool cache, the temporary folder's location. Workflows hard-code them.
- **Software versions** in any compared value, and every other effect of the runner image. If an output differs because the local image has a different tool version, that is a mismatch. The image versions of both sides are recorded next to it ([Runner images](runs.md#runner-images)).
- **Machine size**, where it reaches a compared value, such as a core count written to an output.
- **Line numbers, columns and exit codes.**
- **Whitespace inside a line, letter case, and Unicode forms.** No Unicode normalisation is applied: `é` as one code point and as two are different.
- **Whether a value is masked.**
- **The order of steps** within a job.

## Normalisation rules

The rules apply to every text value of a signal: step names, job display names, output values, annotation titles, messages and paths, summary lines, and artifact names and file paths. Rules N1 to N4 also apply to logs before values are extracted from them. Integers (exit codes, line numbers) and enumerated values (conclusions, levels) are compared as they are.

The rules run in order, N1 to N9, on each side separately. Each side uses its own run identity (rule N5). The only values one side takes from the other are GitHub's service URLs, which the local side replaces too (rule N8).

### N1: decode

Decode bytes as UTF-8, replacing each invalid sequence with U+FFFD. Remove one byte order mark (U+FEFF) at the start.

### N2: line endings and trailing whitespace

Replace each CR LF, and then each lone CR, with LF. Then remove every LF at the end of the value. If the value still contains an LF, it has more than one line: remove the spaces and tabs at the end of each of its lines. A value without an LF keeps its trailing spaces and tabs.

*Why:* Windows shells write CR LF, and trailing whitespace is invisible where these values are shown.

### N3: terminal escape codes

Remove ANSI escape sequences: every match of the regular expressions `\x1b\[[0-?]*[ -/]*[@-~]` (control sequences, such as colours) and `\x1b\][^\x07\x1b]*(\x07|\x1b\\)` (operating system commands, such as hyperlinks).

*Why:* colour depends on whether a tool thinks it writes to a terminal, which can differ for reasons unrelated to the workflow.

### N4: log line prefixes (logs only)

Remove the timestamp at the start of each log line, and the one space after it: a match of `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z` followed by a space. The runner's markers (`##[group]`, `##[endgroup]`, `##[error]` and so on) are kept, because extraction uses them, but no compared value includes them.

### N5: run identity

Each side builds a **run identity table** from its own records: every value that identifies the run, mapped to a placeholder. Replace each occurrence of each value in the text with its placeholder, longest value first.

| Value | Placeholder | Source on GitHub | Source locally |
| --- | --- | --- | --- |
| Run id | `<run-id>` | Run object `id` | Hotstage's run record |
| Job ids (each job's id, which is also its check run id) | `<job-id>` | Job objects `id` | Job records |
| Check suite id | `<check-suite-id>` | Run object `check_suite_id` | Run record |
| Workflow id | `<workflow-id>` | Run object `workflow_id` | Run record |
| Artifact ids | `<artifact-id>` | Artifact objects `id` | Artifact records |
| Repository id and owner id | `<repository-id>`, `<owner-id>` | Run object `repository.id`, `repository.owner.id` | Run record |
| Node ids of the above | `<node-id>` | `node_id` fields | Run record |
| Merge commit SHA (pull requests only) | `<merge-sha>` | `github.sha`, as the probe job records it | The same |
| Pull request number (pull requests only) | `<pr-number>` | The probe job's `github.event.number` | The same |
| Runner names | `<runner-name>` | Job objects `runner_name` | Job records |
| Machine names | `<machine-name>` | None on GitHub: standard hosted runners don't print `Machine name:` in the job log, as the P0-14 smoke test confirmed ([Open questions](open-questions.md), item 6). A machine name that appears in a value, such as a host name a step prints, is left to stability masking | None: so that both sides are treated alike, Hotstage's machine names aren't replaced either |
| Actions service URLs | `<runtime-url>`, `<results-url>`, `<cache-url>`, `<id-token-url>` | `ACTIONS_RUNTIME_URL`, `ACTIONS_RESULTS_URL`, `ACTIONS_CACHE_URL`, `ACTIONS_ID_TOKEN_REQUEST_URL`, as the probe job records them | The same |

Matching rules:

- **Numbers** are replaced only as whole tokens: not preceded or followed by a digit. Numbers with fewer than 6 digits are never replaced, because they would match unrelated values. GitHub's run, job, check suite and artifact ids have 10 or more digits today, and the reference organisation's repository and owner ids are recent, so long too. Hotstage must give each id in the table the same number of digits as the same id in the primary reference run, so that every id is replaced, and so that files containing ids have the same size on both sides.
- **Pull request numbers** are replaced only in the forms `refs/pull/<n>/` and `/pull/<n>` followed by `/`, `?`, `#`, a quote, whitespace or the end of the value: as plain numbers they are too short to replace safely.
- **SHAs** are replaced whole, and so is any prefix of 7 or more characters that appears as a whole hexadecimal token (not preceded or followed by `[0-9a-f]`).
- **Actions service URLs** are replaced where they occur as literal text followed by `/`, `?`, `#`, a quote, whitespace or the end of the value. They are unique to each run, so they don't occur by chance.
- **Runner and machine names** are replaced wherever they occur, as literal text.

The run number and attempt are not in the table: the local run uses the run number of the [primary reference run](baselines.md#what-a-baseline-holds), and attempt 1, so they are identical. Neither are the repository name, the commit and the actor, which are identical by construction ([Running the comparison](runs.md#identity)).

### N6: generated names

Replace these patterns, in this order:

| Pattern | Placeholder | What it covers |
| --- | --- | --- |
| `[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}` | `<guid>` | The runner's script and file command names, and other generated GUIDs |
| `/var/folders/[A-Za-z0-9_+-]{2}/[A-Za-z0-9_+-]+/[TC]/` | `<macos-temp>/` | macOS per-user temporary and cache folders |
| `\btmp\.[A-Za-z0-9]{10}\b` | `<mktemp>` | GNU `mktemp` names |

These are the only pattern rules. A new pattern needs a new [spec version](README.md#versions-of-this-specification), because it can change verdicts: values that differ from run to run on both sides are better left to stability masking.

### N7: annotations

Apply N1 to N6 to the title, message and path. Treat an absent field and `null` as the same. Remove annotations whose message matches the [platform notice list](results.md#maintained-lists). N8 then applies to the title, message and path, as to every other value.

### N8: service URLs

A run presents three service URLs to the workflow: the **server URL**, the **API URL** and the **GraphQL URL** (`github.server_url`, `github.api_url` and `github.graphql_url`, also `GITHUB_SERVER_URL`, `GITHUB_API_URL` and `GITHUB_GRAPHQL_URL`), as the probe job records them. On GitHub they are normally `https://github.com`, `https://api.github.com` and `https://api.github.com/graphql`. Which URLs Hotstage presents is for unit P2-18 to decide; this rule gives the same verdicts whatever it decides.

Each side replaces, with these placeholders, both its own three URLs and GitHub's three URLs, as the primary reference run recorded them:

| Value | Placeholder |
| --- | --- |
| GraphQL URL | `<graphql-url>` |
| API URL | `<api-url>` |
| Server URL | `<server-url>` |

On the reference side the two sets are the same. Matching rules:

- Longest value first, so that a GraphQL URL is replaced before the API URL it starts with.
- A URL is replaced where it occurs as literal text followed by `/`, `?`, `#`, a quote, whitespace or the end of the value. This covers the values derived from it: a link built from the server URL (`${{ github.server_url }}/${{ github.repository }}`), a git remote, an API request URL. The rest of such a value, such as the path after the URL, is compared.
- Other hosts are left alone, even GitHub's: `raw.githubusercontent.com`, `uploads.github.com`.

*Why both sides, and GitHub's URLs on the local side too:* if each side replaced only its own URLs, a GitHub URL written into the workflow, such as `https://github.com/actions/checkout`, would become a placeholder on GitHub's side and stay as it is locally, and the rule would create a difference ([principle 4](README.md#principles)).

*What it hides:* whether a value used the URL the run presented or a GitHub URL written into the workflow. That is the choice P2-18 makes, so it isn't held against Hotstage. Instead, **Hotstage's fidelity report must name the server, API and GraphQL URLs the run presented**, so that a user knows which URLs the workflow saw.

*A limit for P2-18:* if a URL Hotstage presents also occurs in a value for another reason, such as a loopback address and port that a step's own test server uses, the rule would replace it on the local side only. P2-18 must choose URLs for which that can't happen.

### N9: masked outputs

This rule applies to step outputs and job outputs, as the probe records them, on each side separately:

1. An output whose value contains `***` becomes `<masked>`, as a whole.
2. An output that the runner dropped because it may contain a secret, with the warning `Skip output '<name>' since it may contain secret` in the job's log, counts as present, with the value `<masked>`.

A masked value and a dropped output are therefore one equivalence class on both sides: if one side masks an output and the other drops it, they agree, and it isn't a mismatch. An output that is `<masked>` on one side and readable on the other still differs, because whether a value is masked is compared.

*Why:* neither side can see a masked value's content, so only the fact that it is masked can be compared. Whether the runner drops a job output or masks it depends on details of the runner: GitHub's documentation describes the warning, and that the whole output is dropped comes from the runner's source on its main branch, to be confirmed by spike ([Job outputs](units-and-signals.md#job-outputs)).

## Worked examples

### A temporary script in an annotation

A `run` step fails on Linux with `set -u` on, and a problem matcher turns the error into an annotation.

| | GitHub | Hotstage |
| --- | --- | --- |
| Raw message | `/home/runner/work/_temp/3f6d2e0a-8b1c-4f5e-9a7d-2c1b0e9f8a7b.sh: line 3: FOO: unbound variable` | `/home/runner/work/_temp/0c9e1d2f-7a6b-4c3d-8e2f-1a0b9c8d7e6f.sh: line 3: FOO: unbound variable` |
| After N6 | `/home/runner/work/_temp/<guid>.sh: line 3: FOO: unbound variable` | `/home/runner/work/_temp/<guid>.sh: line 3: FOO: unbound variable` |

Equal. Had Hotstage used `/tmp/runner/_temp/...`, the messages would still differ after N6: the temporary folder's location is never ignored.

### A link to the run in an output

A step writes a link to its own run to an output. On GitHub the server URL is `https://github.com` and the run id `20123456789`. For the example, Hotstage presents `https://hotstage.example` as its server URL (P2-18 decides the real one), and it gave the run the id `90000012345`, with as many digits as GitHub's.

| | GitHub | Hotstage |
| --- | --- | --- |
| Raw | `https://github.com/hotstage-corpus/nlpcda/actions/runs/20123456789` | `https://hotstage.example/hotstage-corpus/nlpcda/actions/runs/90000012345` |
| After N5 | `https://github.com/hotstage-corpus/nlpcda/actions/runs/<run-id>` | `https://hotstage.example/hotstage-corpus/nlpcda/actions/runs/<run-id>` |
| After N8 | `<server-url>/hotstage-corpus/nlpcda/actions/runs/<run-id>` | `<server-url>/hotstage-corpus/nlpcda/actions/runs/<run-id>` |

Equal: each side's run id becomes `<run-id>`, and each side's server URL becomes `<server-url>`. The fidelity report of the local run names `https://hotstage.example` as the server URL. Had Hotstage used a different repository name, the values would differ: the name is identical by construction, so it is never normalised.

### A GitHub URL written into the workflow

Another step of the same entry writes `https://github.com/actions/checkout`, written literally in the workflow, to an output.

| | GitHub | Hotstage |
| --- | --- | --- |
| Raw | `https://github.com/actions/checkout` | `https://github.com/actions/checkout` |
| After N8 | `<server-url>/actions/checkout` | `<server-url>/actions/checkout` |

Equal: the local side replaces GitHub's server URL as well as its own. Had it replaced only its own, the values would be `<server-url>/actions/checkout` and `https://github.com/actions/checkout`, a difference the rule created. A link to `https://raw.githubusercontent.com/...` is left alone on both sides.

### A summary with durations and run details

`cmderdev--cmder--tests` writes a table to the job summary with the run id and each test's duration, measured with `Get-Date`. Two lines of it, as reference run 1 wrote them:

```text
| Run | [`20123456789`](https://github.com/hotstage-corpus/cmder/actions/runs/20123456789) |
| Command Script Extensions | ✅ Passed | 1.84 s |
```

In reference runs 2 and 3, the run ids are `20123459999` and `20123470001`, and the durations `2.07 s` and `1.91 s`. Locally, the run id is `90000012345` and the duration `0.96 s`.

After N5 and N8, the first line reads the same on every side, and is compared:

```text
| Run | [`<run-id>`](<server-url>/hotstage-corpus/cmder/actions/runs/<run-id>) |
```

The second line still differs between the reference runs, so it is an [unstable value](results.md#unstable-values) and isn't compared. The summary matches if every other line does. (Step summaries are compared only once P3-03 has a route to observe them on GitHub; see [Step summaries](units-and-signals.md#step-summaries).)

### A timestamp in an artifact's file name

The `publish-ci` job of npgsql/efcore.pg packs NuGet packages with a version suffix that contains the time (`ci.$(date -u +%Y%m%dT%H%M%S)`) and uploads them as an artifact. (The corpus entry `npgsql--efcore-pg--build` leaves that job out, because it publishes, so this example is about the pattern, not about the entry.) The file names differ in every run, on GitHub too:

| | Files in the artifact |
| --- | --- |
| Reference run 1 | `Npgsql.EntityFrameworkCore.PostgreSQL.10.0.0-ci.20261214T101501.nupkg`, `....snupkg` |
| Reference run 2 | `Npgsql.EntityFrameworkCore.PostgreSQL.10.0.0-ci.20261214T112040.nupkg`, `....snupkg` |
| Reference run 3 | `Npgsql.EntityFrameworkCore.PostgreSQL.10.0.0-ci.20261214T123318.nupkg`, `....snupkg` |

No rule normalises the timestamp. The artifact's file list differs between reference runs, so only what is stable is compared: the artifact's name and its number of files, 2 ([Artifacts](results.md#artifacts-under-stability-masking)). A local run that uploads the same artifact with two files matches.

### A platform notice

GitHub adds a warning to a job whose actions run on a Node.js version it is retiring: `Node.js 20 actions are deprecated. The following actions are running on Node.js 20 and may not work as expected: actions/checkout@v4.` The message matches the platform notice list, so it is removed on both sides, and Hotstage doesn't have to reproduce it. If Hotstage has an equivalent notice, it belongs in its fidelity report.
