# Conformance corpus

Hotstage measures parity with GitHub by running a fixed set of real public workflows both locally and on GitHub, and comparing the results ([charter, principle 3](../CHARTER.md#design-principles)). This folder holds that set: the conformance corpus.

Each **entry** identifies one workflow file in a public repository, pinned to an exact commit. It records enough to select the entry, run it, explain what it exercises, and show that its licence allows us to use it. An entry holds no expected results: how results are compared is defined in the [parity specification](../docs/parity/README.md).

Today the folder holds the format and three example entries. Nothing runs the corpus yet.

## Layout

| Path | What it is |
| --- | --- |
| [`entries/`](entries/) | One YAML file per entry, named `<id>.yaml` |
| [`features.yaml`](features.yaml) | The controlled vocabulary for an entry's `features` |
| [`schema/entry.schema.json`](schema/entry.schema.json) | JSON Schema for an entry |
| [`schema/features.schema.json`](schema/features.schema.json) | JSON Schema for `features.yaml` |
| [`schema/osi-licences.schema.json`](schema/osi-licences.schema.json) | The licence ids an entry may have, generated from the SPDX License List |
| [`../scripts/check-corpus.sh`](../scripts/check-corpus.sh) | Checks that span files, which a schema can't express |

The schemas use JSON Schema draft 2020-12.

## An example entry

This is [`entries/brianc--node-postgres--ci.yaml`](entries/brianc--node-postgres--ci.yaml), shortened:

```yaml
# yaml-language-server: $schema=../schema/entry.schema.json
schema-version: "1.1"
id: brianc--node-postgres--ci
source:
  owner: brianc
  repo: node-postgres
  commit: 2a5850fb0db18f5e40a642bbb4a4743de412ab54
workflow: .github/workflows/ci.yml
jobs: all
trigger:
  event: push
  ref: refs/heads/master
platforms:
  - labels: [ubuntu-latest]
    os: linux
    arch: x64
    runner-type: standard
features:
  - job-dependencies
  - matrix
  - services
requirements:
  secrets: []
  variables: []
  network: internet
licence:
  spdx: MIT
  file: LICENSE
  method: github-api
  checked: 2026-12-13
status:
  state: active
provenance:
  added: 2026-12-13
  selection: Example entry for the format (P0-10). A PostgreSQL service container ...
```

The first line lets editors with the YAML language server check the file as you type.

## Field reference

Every field is required unless it says otherwise. No field may hold a username, an email address or other personal data, and no field holds a secret's value.

### `schema-version`

**String**, `MAJOR.MINOR`. Today `"1.0"`, `"1.1"` or `"1.2"`; write `"1.2"` in new entries. Write it in quotes, so that YAML doesn't read it as a number.

The format version the entry is written in. Tools use it to tell whether they can read the entry: see [Versions and changes](#versions-and-changes).

### `id`

**String.** The entry's permanent id, derived from `source`, `workflow` and `variant`:

1. Take the owner, the repository name and the workflow file name without its `.yml` or `.yaml` extension.
2. Lowercase each, and replace every run of characters other than `a` to `z` and `0` to `9` with one hyphen. Remove hyphens at either end.
3. Join the three with two hyphens.
4. If the entry has a [`variant`](#variant), add two hyphens and the variant.

For example, `.github/workflows/ci.yml` in `brianc/node-postgres` gives `brianc--node-postgres--ci`, and the same workflow with the variant `windows` gives `brianc--node-postgres--ci--windows`. The entry's file is `entries/<id>.yaml`.

The id names the entry in results and reports, so it never changes, even when the entry moves to a new commit. Because each part has no double hyphens, the id always splits back into its three parts, or four with a variant. An id is never reused: retire an entry instead of deleting it (see [`status`](#status)).

### `source`

**Object.** The public GitHub repository and the commit the entry is pinned to.

| Field | Type | Meaning |
| --- | --- | --- |
| `owner` | string | The user or organisation that owns the repository, as GitHub spells it |
| `repo` | string | The repository name, as GitHub spells it |
| `commit` | string | The full 40-character commit SHA, lowercase |

Pinning to a full SHA makes every run use the same workflow and code. Branches and tags move, and short SHAs can become ambiguous.

### `workflow`

**String.** The workflow file's path in the repository, such as `.github/workflows/ci.yml`. GitHub only runs workflows directly in `.github/workflows/`, so the schema requires that folder.

### `variant`

**String**, optional, from format 1.1. Lowercase letters and digits, in words joined by single hyphens, at most 40 characters, such as `dispatch` or `windows`.

Tells apart several entries for the same workflow, for example one entry per event, or one per subset of `jobs`. Leave it out when a workflow has only one entry. The variant is the last part of the [`id`](#id), so like the id it never changes. Name it after what sets the entry apart from the workflow's other entries, not after a number.

An entry with a variant must state `schema-version` `"1.1"` or later.

### `jobs`

**`all`, or a list of job ids.** The jobs the entry covers. A job id is the key under `jobs:` in the workflow, not the job's display name.

Use a list to leave out jobs that can't be run, such as a job that publishes a release. A covered job may need jobs that aren't covered, but such an entry can't be compared: jobs that aren't covered are deleted from the workflow before it runs, so the reference collector refuses the entry ([The prepared commit](../docs/parity/runs.md#the-prepared-commit)). Leave out the jobs that need a left-out job too.

### `trigger`

**Object.** The event to simulate.

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `event` | string | yes | The event name, as in the workflow's `on:` key, such as `push` or `pull_request` |
| `ref` | string | yes | The full git ref the event is for (`github.ref`), such as `refs/heads/main` |
| `activity-type` | string | no | The activity type (`github.event.action`), such as `opened`, for events that have them |
| `inputs` | map | no | `workflow_dispatch` inputs, by name. Values are strings, numbers or booleans. Only allowed when `event` is `workflow_dispatch` |
| `payload` | string | no | A payload fixture, as a path relative to `corpus/` under `payloads/` |

`event` must be one of the events in GitHub's workflow syntax, as listed in the schema. `workflow_call` isn't allowed: a reusable workflow is covered by an entry for a workflow that calls it.

`ref` decides whether branch and tag filters match, and what the workflow sees as `github.ref`. For a push, use the branch the workflow runs on, usually the default branch.

Leave `payload` out when the event needs nothing more than the defaults. The fixture format isn't defined yet, so no entry uses one today.

### `platforms`

**List of objects**, at least one. Each distinct runner the covered jobs ask for, after matrix expansion. If a matrix runs the same job on three operating systems, list three platforms.

| Field | Type | Meaning |
| --- | --- | --- |
| `labels` | list of strings | The `runs-on` labels, with expressions resolved |
| `os` | `linux`, `macos` or `windows` | The operating system the labels imply (`runner.os`, lowercased) |
| `arch` | `x64` or `arm64` | The CPU architecture the labels imply (`runner.arch`, lowercased) |
| `runner-type` | `standard` or `larger` | `standard` for GitHub-hosted runners that every public repository can use; `larger` for GitHub's larger runners, which an organisation sets up and pays for |

Tools select entries by operating system and architecture from these fields, so they aren't repeated in `features`. Self-hosted runners can't be used: the corpus must run on GitHub as well as locally.

Common standard labels, as GitHub documents them in [GitHub-hosted runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners):

| Labels | `os` | `arch` |
| --- | --- | --- |
| `ubuntu-latest`, `ubuntu-26.04`, `ubuntu-24.04`, `ubuntu-22.04`, `ubuntu-slim` | `linux` | `x64` |
| `ubuntu-26.04-arm`, `ubuntu-24.04-arm`, `ubuntu-22.04-arm` | `linux` | `arm64` |
| `windows-latest`, `windows-2025`, `windows-2025-vs2026`, `windows-2022` | `windows` | `x64` |
| `windows-11-arm`, `windows-11-vs2026-arm` | `windows` | `arm64` |
| `macos-latest`, `macos-26`, `macos-15` | `macos` | `arm64` |
| `macos-26-intel`, `macos-15-intel` | `macos` | `x64` |

This table was checked on 2026-12-13. GitHub adds labels and changes where `-latest` labels point, so check its page when you add an entry.

GitHub changes where `-latest` labels point. Check its page when you add an entry.

### `features`

**List of strings.** What the covered jobs exercise, as ids from [`features.yaml`](features.yaml). Empty (`[]`) if they exercise none.

List a feature when a covered job uses it directly, or through an action whose behaviour you know, such as `actions/setup-node` writing to `GITHUB_PATH` and using the cache. Don't list a feature because a job that isn't covered uses it. The order doesn't matter.

Features let tools select entries ("every entry with service containers") and let reports show parity by feature. If no feature fits something an entry exercises, propose a new one (see [Adding a feature](#adding-a-feature)).

### `requirements`

**Object.** What the covered jobs need beyond a standard runner.

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `secrets` | list of names | yes | The secrets the jobs read, by name only. `GITHUB_TOKEN` is always available, so it isn't listed. `[]` if none |
| `variables` | list of names | yes | The configuration variables (`vars` context) the jobs read, by name only. `[]` if none |
| `network` | `none`, `github` or `internet` | yes | The network access the jobs need: none at all; GitHub's own services only (github.com, its API, `*.githubusercontent.com`, ghcr.io, and the Actions services); or any other host, such as a package registry |
| `other` | list of strings | no | Anything else that makes the entry hard to run, one sentence each |

`secrets` and `variables` are required, even when empty, so that "none" is stated rather than forgotten. A runner uses them to know which names it must provide before it starts.

### `determinism`

**List of strings**, optional, from format 1.2. Why the entry's results can change between runs with the same inputs, as one or more of these classes, each at most once:

| Class | When it applies |
| --- | --- |
| `time-dependent` | The results depend on the date or time of the run: a check against today's date, durations written to outputs or summaries, timestamps in artifacts |
| `external-content` | The results depend on content outside the pinned commit and the action references the run resolves, which changes over time: latest or nightly releases, vulnerability and advisory databases, links checked on the web, scripts or repositories fetched from a branch, public APIs. Installing pinned versions, or versions fixed by a lock file, doesn't count |
| `moving-refs` | A covered job, or a local action or local reusable workflow it uses, references an action or reusable workflow by a branch name, such as `@main`. Check with `gh api repos/<owner>/<repo>/branches/<ref>`: some branches look like tags, such as `ruby/setup-ruby@v1` |

Leave the field out when none applies: the entry is then treated as deterministic. Say what makes the entry depend on time or external content in `requirements.other`.

The comparison rules use the field: entries that are `time-dependent` or `external-content` get a fresh set of reference runs every time the corpus runs, and every action reference is pinned to the commit GitHub resolved, whatever the class. See [Running the comparison](../docs/parity/runs.md#determinism).

An entry with `determinism` must state `schema-version` `"1.2"` or later.

### `licence`

**Object.** The repository's licence at the pinned commit, and how it was checked. The corpus only includes repositories under licences approved by the [Open Source Initiative](https://opensource.org/licenses).

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `spdx` | string | yes | The licence's SPDX id. It must be in [`schema/osi-licences.schema.json`](schema/osi-licences.schema.json) |
| `file` | string | yes | The licence file's path in the repository at the pinned commit |
| `method` | `github-api` or `manual` | yes | `github-api`: the licence GitHub detects for that commit. `manual`: a person read the licence file, because GitHub detects none or the wrong one |
| `checked` | date | yes | The date the licence was checked, as `YYYY-MM-DD` |
| `note` | string | if `manual` | Why the licence was checked by hand, or anything else a reviewer should know |

Record the licence as GitHub reports it, even when GitHub uses an older SPDX id such as `GPL-3.0`. If GitHub reports `NOASSERTION` or `other`, read the licence file and use `manual` with a note.

### `status`

**Object.** Whether the entry is in use.

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `state` | `active`, `quarantined` or `retired` | yes | `active`: in use. `quarantined`: kept, but left out of runs until the reason is fixed. `retired`: no longer used, kept so that its id is never reused |
| `reason` | string | unless `active` | Why the entry is quarantined or retired |
| `since` | date | unless `active` | The date the entry entered its current state |
| `issue` | URL | no | The issue in hotstage/hotstage that tracks it. Not allowed when `active` |

An active entry has only `state`.

### `provenance`

**Object.** Where the entry came from.

| Field | Type | Meaning |
| --- | --- | --- |
| `added` | date | The date the entry was added, as `YYYY-MM-DD` |
| `selection` | string | How and why the workflow was chosen, such as the harvest that found it or the gap it shows |

## Adding an entry by hand

You need the [GitHub CLI](https://cli.github.com/) (`gh`), signed in, and the tools in [Validating locally](#validating-locally).

1. **Choose a workflow** in a public repository that runs on GitHub-hosted runners. Avoid workflows that publish, deploy or write to other systems.

2. **Pin the commit.** Take the current commit of the default branch:

   ```sh
   repo=owner/name
   branch=$(gh api "repos/$repo" --jq .default_branch)
   gh api "repos/$repo/commits/$branch" --jq .sha
   ```

3. **Confirm the workflow exists at that commit:**

   ```sh
   gh api "repos/$repo/contents/.github/workflows/ci.yml?ref=<sha>" --jq .path
   ```

4. **Check the licence at that commit.** The repository must have an OSI-approved licence:

   ```sh
   gh api "repos/$repo/license?ref=<sha>" --jq '.path + " " + .license.spdx_id'
   ```

   The first value is `licence.file`, the second `licence.spdx`.

5. **Work out the id** from the owner, repository and workflow file name, and the variant if the workflow already has an entry or needs more than one (see [`id`](#id) and [`variant`](#variant)). Copy an existing file in `entries/` to `entries/<id>.yaml`.

6. **Fill in each field** from the workflow at the pinned commit, using the reference above. Read the whole workflow, and any local actions or reusable workflows it uses, before you choose `features` and `requirements`.

7. **Validate** (next section), and open a pull request.

## Validating locally

Run these from the repository root. They are what the `corpus` CI job runs.

Install check-jsonschema at the version CI uses, in a virtual environment:

```sh
venv="${TMPDIR:-/tmp}/check-jsonschema"
python3 -m venv "$venv"
"$venv/bin/pip" install --require-hashes --only-binary :all: \
  -r .github/requirements/check-jsonschema.txt
```

Install [mikefarah's yq](https://github.com/mikefarah/yq), version 4, at the version and SHA-256 in the `corpus` job in [`ci.yml`](../.github/workflows/ci.yml). Another program called `yq` exists, a Python wrapper around jq; the script refuses it. If `yq` on your `PATH` is not the right one, set `YQ` to the right one's path.

Then run:

```sh
"$venv/bin/check-jsonschema" --check-metaschema corpus/schema/*.json
"$venv/bin/check-jsonschema" --schemafile corpus/schema/features.schema.json corpus/features.yaml
"$venv/bin/check-jsonschema" --schemafile corpus/schema/entry.schema.json corpus/entries/*.yaml
scripts/check-corpus.sh
```

`scripts/check-corpus.sh` checks the rules that span files:

- each file in `entries/` is named `<id>.yaml` from its own `id`;
- each `id` is the one derived from its `source`, `workflow` and `variant`;
- no two entries have the same `id`;
- every `features` value is in `features.yaml`;
- every `trigger.payload` file exists;
- feature ids in `features.yaml` are unique; and
- every `census` value in `features.yaml` is a category in the [census taxonomy](../tools/census/taxonomy.csv).

[`scripts/test-check-corpus.sh`](../scripts/test-check-corpus.sh) tests the schema and that script against small corpora, some valid and some not. Run it after you change either; it needs the same tools:

```sh
CHECK_JSONSCHEMA="$venv/bin/check-jsonschema" scripts/test-check-corpus.sh
```

## The feature vocabulary

[`features.yaml`](features.yaml) lists every feature an entry may name. Each feature has:

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `id` | string | yes | The permanent id, in kebab-case |
| `description` | string | yes | One sentence that says when an entry has the feature |
| `census` | list of strings | yes | The [complaint census](../docs/research/complaint-census.md) categories the feature relates to, most relevant first, so that parity results can be read against what users complain about |
| `syntax` | list of strings | no | The workflow keys that signal the feature, as paths in GitHub's workflow syntax, so that tools can suggest features for a workflow. Absent when no key does |

The list was derived from GitHub's workflow syntax (as [SchemaStore's workflow schema](https://www.schemastore.org/github-workflow.json) describes it) and from the census categories. Operating systems, architectures and runner types aren't features, because `platforms` records them.

### Adding a feature

Open a pull request that adds the feature to `features.yaml`, in the group it belongs to, and says which entries need it. A new feature must describe something a workflow can exercise that no existing feature covers, and must be testable from the workflow and the jobs' behaviour.

Feature ids are permanent: never rename, reuse or remove one, because results and reports refer to them. Adding a feature doesn't change the format version (see below). Removing one, or changing what it means, is a breaking change.

## Versions and changes

The format has a version, `MAJOR.MINOR`, which each entry states in `schema-version`. It covers the entry schema and the meaning of every field. Today's version is **1.2**.

| Version | Change |
| --- | --- |
| 1.0 | The first format |
| 1.1 | Adds the optional [`variant`](#variant), so that one workflow can have several entries. The id gains the variant as a fourth part |
| 1.2 | Adds the optional [`determinism`](#determinism), which says why an entry's results can change between runs |

- **Backwards-compatible additions bump the minor version**, for example 1.0 to 1.1. These are a new optional field, or a new allowed value such as a new event name or operating system. The schema's `schema-version` enum gains the new version, and existing entries stay valid without change. A tool that reads 1.N reads every entry from 1.0 to 1.N. An entry that uses an addition must state the version that added it.
- **Anything else needs a new major version**, for example 1.x to 2.0. That includes removing or renaming a field, adding a required field, narrowing what a field allows, or changing a field's meaning. The same pull request migrates every entry to the new version, so that all entries always share one major version.

Every change to the format is made in a pull request that updates the schema, this README and, for a major version, every entry. Adding a feature to `features.yaml` or a licence to the licence list doesn't change the version, because it changes the data the format refers to, not the format.

### Updating the licence list

[`schema/osi-licences.schema.json`](schema/osi-licences.schema.json) is generated from the [SPDX License List](https://github.com/spdx/license-list-data). Its `$comment` names the list version. To update it, download `json/licenses.json` from a release of `spdx/license-list-data`, and from the repository root run:

```sh
jq --indent 2 '{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$comment": ("Generated from the SPDX License List " + .licenseListVersion + " (json/licenses.json in spdx/license-list-data at tag v" + .licenseListVersion + "): every licence id with isOsiApproved true, deprecated ids included, because GitHub still reports some of them (for example GPL-3.0). Do not edit by hand; see corpus/README.md, \"Updating the licence list\"."),
  "title": "OSI-approved SPDX licence ids",
  "description": "The licences a corpus entry may have: the SPDX ids of licences approved by the Open Source Initiative.",
  "type": "string",
  "enum": ([.licenses[] | select(.isOsiApproved) | .licenseId] | sort)
}' licenses.json > corpus/schema/osi-licences.schema.json
```

If a licence disappears from the list, check whether any entry uses it before you merge.

## Prior art

The format borrows from other conformance suites:

- **[test262](https://github.com/tc39/test262)** (ECMAScript): each test names its `features` from one controlled list, `features.txt`, and a lint check rejects unknown or repeated ones. Here, `features.yaml` plays that part, with a description and census categories for each feature, and `scripts/check-corpus.sh` does the check.
- **[web-platform-tests](https://web-platform-tests.org/)**: its manifest carries a single integer `version` and is rebuilt when the version changes, and expected results live outside the tests. Here, every entry carries `schema-version`, and expected results are kept out of entries.
- **[Kubernetes conformance](https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/conformance-tests.md)**: tests are promoted and demoted through an explicit process, and each records the release it was added in. Here, `status` has explicit states with a required reason, and `provenance.added` records when an entry joined.
- **[SchemaStore's workflow schema](https://www.schemastore.org/github-workflow.json)**: the source for the event names in `trigger.event`, the workflow keys in each feature's `syntax`, and the habit of rejecting unknown keys (`additionalProperties: false`) so that typos fail.
