# Classifying census items

These are the rules for reading and classifying the items of the [complaint census](../../docs/research/complaint-census.md). The census decides what Hotstage builds first, so accuracy matters more than speed. Read every item. Don't classify by keyword, and don't write a script that assigns categories.

## Input and output

- The taxonomy is [taxonomy.csv](taxonomy.csv). Read all of it first. It has `category` rows, whose codes you may use as primary or secondary categories, and `exclusion` rows, for items that are not complaints or limitations.
- `classify.py export` writes the input: JSON Lines files with one item per line. Each has source, item_id, kind (issue, hn_story or hn_comment), url, title (for an HN comment, the title of the story it is under), state, state_reason, labels, created_at, text (shortened to 1,500 characters), and for some HN stories the link they point to.
- Write one CSV file for each input file, with Python's csv module or another tool that escapes commas and quotes.

## Output columns (exactly these, with a header row)

`source,item_id,status,exclude_reason,primary,secondary,ambiguous,paraphrase`

- source, item_id: copied from the input.
- status: `classified` or `excluded`.
- exclude_reason: an exclusion code when excluded, else empty.
- primary: one category code when classified, else empty.
- secondary: zero to three other category codes, separated by `;`, else empty.
- ambiguous: `yes` or `no` for classified items (empty when excluded). Say yes when the primary category is a close call, or the text is too thin to be sure.
- paraphrase: for classified items, one line in your own words, at most 160 characters, describing the complaint or limitation. For excluded items, an optional short note (also your own words) on why, or empty.

Every input item must have exactly one output row.

## Privacy and wording (strict)

- Never write a username, handle, real name, email address or `@` anywhere.
- Never quote the item. Paraphrase in plain neutral words. A run of 8 or more words copied from the text fails validation. Don't copy error messages either; describe them ("panic when parsing a matrix").
- Classify from the exported text. Don't add anything from other sources to the paraphrase.
- British/Canadian spelling in paraphrases (behaviour, licence, organisation).

## Sources

- nektos/act: the main local runner. Labels like kind/bug, kind/feature-request, meta/duplicate, stale help but don't decide on their own.
- actions-oss/act-cli and gitea.com/gitea/act: forks of act.
- ChristopherHX/github-act-runner: a self-hosted runner for GitHub/Gitea built on act's executor.
- ChristopherHX/runner.server: a local GitHub Actions server that runs the official runner; also has Azure Pipelines support. Items about Azure Pipelines (often titled "azp:" or about the azp VS Code extension) are `other-ci`.
- catthehacker/docker_images: the runner images most act users pull.
- bahdotsh/wrkflw: a newer local runner.
- hn: Hacker News stories and comments found by searching for act and running GitHub Actions locally.

## Deciding whether to include

Include anything that describes a complaint, bug or limitation that a user hit when running GitHub Actions workflows locally (or with these tools), including:

- bug reports, even if closed as stale or not planned (stale is not a reason to exclude);
- feature requests for GitHub Actions behaviour that the tool lacks (it doesn't match GitHub), or for a limitation users hit;
- questions that reveal a gap ("works on GitHub but not locally", "how do I get services to work", no answer that it already works);
- HN comments that complain about act or local runners, or about not being able to test workflows locally at all (`push-and-wait`).

Exclude, with a reason code:

- `duplicate`: labelled meta/duplicate or closed with state_reason duplicate, or the same post repeated (an HN comment or story posted again with the same text). Separate issues that report the same problem are not duplicates: classify each one, because how often a problem is reported is part of the evidence;
- `question`: a how-to question with no limitation shown;
- `meta`: release or version-bump requests, packaging, project admin, typos, test or deleted issues;
- `feature-unrelated`: features unrelated to fidelity or a user-facing limitation;
- `other-ci`, `spam`, `no-info` as in the taxonomy;
- `off-topic` (HN): not about running GitHub Actions locally or these tools. The word "act" often means something else; read the context;
- `not-complaint` (HN or issues): praise, a recommendation ("just use act"), an announcement or a neutral mention with no complaint. An HN story that launches a new local runner is `not-complaint` unless its text describes the problems with existing tools; then classify those problems.

## Choosing the primary category

Pick the category for the root of the complaint, as far as the text shows. Use secondary codes for other aspects that are clearly present. Rules for common close calls:

- A tool or package missing from the image, or a different version: `env-drift`. The image being too big, slow to pull or hard to choose: `setup-images`.
- "Works on GitHub, fails locally" with a clear cause: the specific category. With no clear cause, or general distrust of local results: `env-drift`.
- action.yml `using: node20` not supported, Docker actions, pre/post steps: `action-runtime`.
- set-output, GITHUB_ENV, GITHUB_OUTPUT, step outputs, needs, if/status behaviour of steps: `runner-semantics`. Wrong values inside `${{ }}` or of contexts: `expressions-contexts`.
- actions/checkout, copying the repository, file ownership in containers: `workspace-files`.
- Cannot connect to the Docker daemon, socket paths, Podman, Colima: `container-engines`. Docker used by the job's own steps: `docker-in-job`.
- Fails on arm64 or Apple Silicon: `cpu-arch`. Slow on Apple Silicon: `performance`.
- runs-on macos or windows jobs: `os-jobs`. act itself on a Windows/macOS host (paths, WSL): `host-os`.
- `if: ${{ !env.ACT }}` and editing workflows for local runs: `act-guards`.
- Registration, job dispatch and runner protocol of runner services: `runner-service`.
- Crashes or hangs with no more specific cause: `stability`.
- Unclear errors, flags, config files, docs: `cli-ux`.
- Use `other` only when nothing fits, and say what it is in the paraphrase.

## Check

Check each file before you merge it, and fix every problem reported:

```sh
python3 tools/census/classify.py import --dry-run FILE.csv
```

Confirm that the file has one row for each input line.
