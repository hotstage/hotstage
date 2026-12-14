# Corpus harvest tooling

These scripts find, screen and select the real public workflows in the [conformance corpus](../../corpus/README.md). The criteria, targets, method and results of the corpus v1 harvest are in [docs/research/corpus-v1.md](../../docs/research/corpus-v1.md). The harvest data is in [data/corpus-harvest](../../data/corpus-harvest/).

This is research tooling, not product code. It is written in Python with the standard library only, like [tools/census](../census/), and calls two programs: the GitHub CLI for every GitHub request, and yq to parse YAML. **It does not set Hotstage's implementation language,** which hasn't been chosen.

## Files

| File | What it is |
| --- | --- |
| [`harvest.json`](harvest.json) | Every search query, the cut-off dates, the limits and the coverage targets. |
| [`discover.py`](discover.py) | Runs the searches and lists the repositories they find. |
| [`fetch.py`](fetch.py) | Reads each repository's metadata and workflows at its default branch's current commit, and the metadata of every action they use. |
| [`screen.py`](screen.py) | Applies the criteria that can be checked automatically. |
| [`detect.py`](detect.py) | Works out a workflow's trigger, runners, jobs and safety flags. |
| [`features.py`](features.py) | Suggests the [features](../../corpus/features.yaml) each job uses. |
| [`rules.py`](rules.py) | The tables those two use: runner labels, actions and commands with side effects, tools and setup actions. |
| [`choose.py`](choose.py) | Selects entries towards the targets, taking the reader's decisions into account. |
| [`show.py`](show.py) | Prints a workflow, and everything it runs, for a person to read. |
| [`entries.py`](entries.py) | Checks each pin and licence, and writes the entries. |
| [`report.py`](report.py) | Writes the results tables in [docs/research/corpus-v1-results.md](../../docs/research/corpus-v1-results.md). |
| [`subsets.py`](subsets.py) | Counts the corpus subsets the parity targets apply to, and writes the tables in [docs/parity/targets.md](../../docs/parity/targets.md#subsets). |
| [`common.py`](common.py) | GitHub access, the cache, YAML parsing and CSV files. |

## What you need

- Python 3.11 or later.
- The [GitHub CLI](https://cli.github.com/), signed in (`gh auth login`). Every repository is public, so a token with no scopes is enough.
- [mikefarah's yq](https://github.com/mikefarah/yq), version 4, as in [corpus/README.md](../../corpus/README.md#validating-locally). Set `YQ` to its path if `yq` on your `PATH` is another program.

## Running a harvest

Run every command from the repository root.

```sh
python3 tools/corpus/discover.py   # about 5 minutes: search rate limits
python3 tools/corpus/fetch.py      # about 8 minutes for 7,700 repositories
python3 tools/corpus/screen.py     # about 25 seconds for 45,600 workflows
python3 tools/corpus/choose.py     # about 10 seconds; lists workflows not yet read
```

`discover.py` writes `queries.csv` and `candidates.csv`; `fetch.py` writes `repositories.csv`; `screen.py` writes `workflows.csv`; `choose.py` writes `selection.csv`. All are in [data/corpus-harvest](../../data/corpus-harvest/).

Then read, as the next section sets out, until every selected workflow has been read and included. Finally:

```sh
python3 tools/corpus/entries.py    # about 20 seconds: two requests per entry
python3 tools/corpus/report.py
```

### Reading

`choose.py` prints the selected workflows that have no row in `data/corpus-harvest/review.csv` yet, as `repo_id:path`. For each one:

1. Print it with `python3 tools/corpus/show.py <repo_id:path>`. This shows the screening's summary, the workflow, every local action and local reusable workflow it uses, the steps of the remote composite actions it uses, and the type of every other action.
2. Read all of it. Check every step and every action against the safety criteria, check the suggested features, and work out anything the screening couldn't, such as the runners of a matrix built at run time.
3. Add a row to `review.csv` to include or exclude it (see [its README](../../data/corpus-harvest/README.md#reviewcsv)).

Then run `choose.py` again. Excluding a workflow can bring others into the selection, so repeat until it lists nothing.

`show.py` doesn't follow a reusable workflow whose `uses:` value is a block scalar (`uses: |` and a path on the next line): it shows the call, but not the workflow. Read such a workflow with `gh api` at the same ref.

### The cache

`fetch.py` keeps the text of every workflow and action, and the results of screening, in a cache: by default `~/.cache/hotstage-corpus`, or the folder in `HOTSTAGE_CORPUS_CACHE`. The scripts refuse a cache inside the repository. **Never commit it:** the corpus never copies workflow files into this repository.

Re-running `fetch.py` reuses the cache. `fetch.py --refresh` reads every repository again, which moves every pin to the current commit: do that only for a new harvest.

### Counting the target subsets

`subsets.py` works on the entries in `corpus/entries/`, not on the harvest data. It reads each entry's workflow at its pinned commit, with the reusable workflows and local actions its covered jobs use, and keeps them in the same cache (`subsets.json`), so a second run needs no network. It takes about 10 seconds with an empty cache.

```sh
python3 tools/corpus/subsets.py --check docs/parity/targets.md   # do the tables match?
python3 tools/corpus/subsets.py --write docs/parity/targets.md   # update them
```

Run it after any change to the corpus, and update the targets as [How targets change](../../docs/parity/targets.md#how-targets-change) says.

### Repeating the harvest

The queries in `harvest.json` and the request log in `queries.csv` let anyone run the same searches. The results won't be identical: search results, repositories and their default branches change over time. A new harvest is a new version of the corpus, with its own document.

## How screening works

`screen.py` applies the criteria in [docs/research/corpus-v1.md](../../docs/research/corpus-v1.md#selection-criteria) in this order:

1. **Repository:** licence detected by GitHub and in the OSI list, public, not archived, not a fork or mirror, and a commit since the activity cut-off.
2. **Trigger:** a push to the default branch, a pull request against it, or a dispatch, in that order of preference, with branch filters evaluated the way GitHub does.
3. **Jobs:** each job's `runs-on` is resolved for every combination of its matrix, and for jobs that call a reusable workflow, for every job it calls. A job is left out if it runs anywhere but a standard runner, or if it uses an action or a command in the unsafe lists in [`rules.py`](rules.py), and so is every job that needs it.
4. **Size:** the workflow and the local files it uses are at most `max_workflow_lines` lines, and the covered jobs expand to at most `max_jobs` jobs.

Screening is deliberately cautious, but it can't see everything: it flags whatever needs a reader's judgement, such as `actions/github-script`, write permissions and secrets, and the reader checks every selected workflow in full.

Feature detection in [`features.py`](features.py) is a set of heuristics, and only suggests features. The reader confirms them, and corrects them in `review.csv`.

## How selection works

`choose.py` adds one workflow at a time: the one that does most for the targets still unmet, within the caps per repository and per owner, the ecosystem share and the share of entries with secrets. A candidate scores for each feature, operating system, star band and new ecosystem it brings, in proportion to how far each target is from being met; long workflows and many jobs cost a little; and a workflow a reader has already included gets a small bonus, so that reading isn't wasted. Ties break on a hash, so the same data gives the same selection.

Two rules keep unread workflows that would almost certainly be excluded out of the selection:

- **Guarded workflows.** A workflow whose every covered job only runs in the original repository, behind a condition such as `github.repository == 'owner/name'`, is passed over unless a reader includes it.
- **Exhausted repositories.** Once a reader has excluded 3 workflows of a repository and included none, its other unread workflows are passed over. Without this rule, a repository with many release and automation workflows sends them to the reader one after another.

A workflow that a reader includes stays in the pool, but the greedy selection can still pass it over when the other entries already cover what it brings.

## Licences

`entries.py` reads the licence GitHub detects at the pinned commit, with `?ref=`. For a ref, GitHub often doesn't run its detection, and answers `NOASSERTION`. In that case, if the licence file at the commit is the same blob as on the default branch, the licence detected on the default branch applies, since the text is the same. The entry records such a licence with the `manual` method and a note that says where it came from, and the reader reads each such licence file before the entries are published. Otherwise the workflow is left out.

## Rate limits

- Code search allows about 10 requests a minute and repository search 30; `discover.py` paces each to its limit and runs them side by side.
- `fetch.py` reads 15 repositories per GraphQL request and 25 actions per request, six requests at a time. A harvest of 7,700 repositories uses about 600 of the 5,000 GraphQL points an hour.
- `entries.py` makes two requests per entry, eight at a time.
- Every request backs off and retries on rate limits and server errors.
