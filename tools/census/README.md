# Complaint census tooling

These scripts collect, classify and rank what users complain about in local runners for GitHub Actions. The results and the method are in [docs/research/complaint-census.md](../../docs/research/complaint-census.md). The data is in [data/census](../../data/census/).

This is research tooling, not product code. It is written in Python with the standard library only, so that anyone can run it without installing anything. **It does not set Hotstage's implementation language,** which hasn't been chosen.

## Files

| File | What it is |
| --- | --- |
| [`sources.json`](sources.json) | Every source and search query, and the collection cut-off date (`until`). |
| [`taxonomy.csv`](taxonomy.csv) | The categories and exclusion reasons, with what each one covers. |
| [`classifying.md`](classifying.md) | The rules for reading and classifying items. |
| [`collect.py`](collect.py) | Collects the metadata of every issue, story and comment. |
| [`classify.py`](classify.py) | Prepares items for reading, then checks and merges the classifications. |
| [`analyse.py`](analyse.py) | Ranks the categories and draws the random review sample. |

## What you need

- Python 3.11 or later.
- A GitHub token, for the GraphQL API. The scripts use `GITHUB_TOKEN` (or `GH_TOKEN`) if it is set, and otherwise ask the [GitHub CLI](https://cli.github.com/) with `gh auth token`. A token with no scopes is enough, because every repository is public.
- Network access to `api.github.com`, `gitea.com` and `hn.algolia.com`.

## Re-running the census

Run every command from the repository root.

### 1. Collect

```sh
python3 tools/census/collect.py
```

This takes about 30 seconds. It writes:

- `data/census/items.csv`: the metadata of every item created before `until` in `sources.json`;
- `data/census/queries.csv`: every request it made, with the number of results; and
- a text cache, by default in `~/.cache/hotstage-census/texts.jsonl` (change it with `--cache-dir`). The cache holds the title and text of each item, so that readers can classify them. It must stay outside the repository; the script refuses a path inside it. **Never commit it.**

The CSV files hold metadata only: no usernames, email addresses or text of issues and comments.

To repeat this census exactly, keep `until` as it is. Counts can still change a little: issues get deleted or transferred, and reactions and comments keep changing. To take a new census, change `until` and record the change.

### 2. Classify

Export the items that have no classification yet into batches for reading:

```sh
python3 tools/census/classify.py export --work /tmp/census-batches
```

Each batch is a JSON Lines file with each item's title, labels, state and the first 1,500 characters of its text. Read every item and classify it as [classifying.md](classifying.md) sets out. Write one CSV file for each batch, with the columns of `data/census/classifications.csv` (see [its README](../../data/census/README.md)).

Check the files, then merge them:

```sh
python3 tools/census/classify.py import --dry-run /tmp/census-out/*.csv
python3 tools/census/classify.py import /tmp/census-out/*.csv
python3 tools/census/classify.py check
```

`import` rejects the whole set if any row has an unknown code, a missing paraphrase, an `@`, or a run of eight or more words copied from the item's text. `check` confirms that every item in `items.csv` is classified exactly once.

Existing classifications are kept: after a new collection, only new items are exported. To reclassify an item, import a new row for it.

### 3. Analyse

```sh
python3 tools/census/analyse.py
```

This writes `data/census/results.csv` and the generated tables in [docs/research/complaint-census-results.md](../../docs/research/complaint-census-results.md). The review sample uses a fixed seed (`--seed`, default 20261213), so the same data gives the same sample.

## Rate limits and terms

- GitHub: about 25 GraphQL requests for the whole census, far below the hourly limit. The scripts back off on HTTP 403 and 429 and wait for the rate limit to reset.
- Gitea: one request per page of 50 issues, and one per issue for its reaction count.
- Hacker News: the public [Algolia HN Search API](https://hn.algolia.com/api), one request per query, splitting the date range only when a query has more than 1,000 hits.

The scripts send a `User-Agent` that names the project. They only read public data, and they store no personal data in the repository.
