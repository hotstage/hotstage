# Continuous integration

Every pull request and every push to `main` runs the checks in [`.github/workflows/ci.yml`](../.github/workflows/ci.yml). Each job's name is a status check. Renaming a job renames its check, which then needs updating in the repository's rules.

No check needs a secret, so the checks run the same way on pull requests from forks.

## The checks

| Check | Tool | What it enforces |
| --- | --- | --- |
| `markdown` | [markdownlint-cli2](https://github.com/DavidAnson/markdownlint-cli2) | Markdown style, with the rule changes in `.markdownlint-cli2.jsonc` and `.github/.markdownlint-cli2.jsonc` |
| `links` | [lychee](https://lychee.cli.rs/) | Links in Markdown and YAML files work, including relative links and `#anchors`. Settings: `lychee.toml` |
| `yaml` | [yamllint](https://yamllint.readthedocs.io/) | YAML syntax and style for workflows, issue forms and configs. Settings: `.yamllint.yml` |
| `workflows` | [actionlint](https://github.com/rhysd/actionlint) | Workflow files are valid, including the shell in `run:` steps (through shellcheck). Settings: `.github/actionlint.yaml` |
| `editorconfig` | [editorconfig-checker](https://github.com/editorconfig-checker/editorconfig-checker) | Files follow `.editorconfig`: UTF-8, LF line endings, final newline, no trailing spaces, indentation. Settings: `.editorconfig-checker.json` |
| `file-length` | [`scripts/check-file-length.sh`](../scripts/check-file-length.sh) | Every handwritten text file is at most 500 lines |
| `corpus` | [check-jsonschema](https://check-jsonschema.readthedocs.io/) and [`scripts/check-corpus.sh`](../scripts/check-corpus.sh), which uses [yq](https://github.com/mikefarah/yq) | The conformance corpus: the schemas are valid JSON Schema, `corpus/features.yaml` and every entry match their schemas, and the rules across files hold (ids, feature ids, fixtures). [`scripts/test-check-corpus.sh`](../scripts/test-check-corpus.sh) tests those checks. See [corpus/README.md](../corpus/README.md) |

A separate workflow, [`.github/workflows/scorecard.yml`](../.github/workflows/scorecard.yml), runs [OpenSSF Scorecard](https://scorecard.dev/) on each push to `main` and weekly. It publishes the results and uploads them to the repository's code scanning alerts. It doesn't run on pull requests.

## Running the checks locally

Run these from the repository root. Use the versions that the workflow pins, so that you get the same results as CI.

```sh
npx markdownlint-cli2@0.24.2      # markdown (the version that markdownlint-cli2-action bundles)
lychee --remap "^https?://github\.com/hotstage/hotstage/(?:blob|tree)/main/(.*)\$ file://$PWD/\$1" .  # links
yamllint --strict .               # yaml
actionlint                        # workflows (also runs shellcheck if it is installed)
editorconfig-checker              # editorconfig
scripts/check-file-length.sh      # file-length
```

The `corpus` check needs check-jsonschema and yq; [corpus/README.md](../corpus/README.md#validating-locally) gives the commands.

The `links` check reads [lychee's configuration](../lychee.toml). Set `GITHUB_TOKEN` to avoid GitHub's rate limits; a token with no scopes is enough. The `--remap` option checks links to files on `main`, such as those in issue forms, against your checkout instead. A pull request can then link to a file or section that it adds.

To install yamllint at the version CI uses: `pip install --require-hashes -r .github/requirements/yamllint.txt`. check-jsonschema installs the same way from `.github/requirements/check-jsonschema.txt`.

## Updating tool versions

- **Actions** are pinned to full commit SHAs, with the version in a comment. [Dependabot](../.github/dependabot.yml) proposes updates weekly, as one pull request.
- **actionlint, editorconfig-checker and yq** are downloaded from their GitHub releases and checked against a SHA-256. To update one, change its URL and SHA-256 together in `ci.yml`. Take the SHA-256 from the release's checksums file (for yq, `checksums-bsd`).
- **yamllint and check-jsonschema** are installed from `.github/requirements/yamllint.txt` and `.github/requirements/check-jsonschema.txt`, which pin every package by hash. Dependabot proposes updates weekly, as one pull request for both, and regenerates the files with `uv pip compile`. To update one by hand, change the version in its `.in` file in `.github/requirements/`. Then, in that folder, run the `uv pip compile` command at the top of its `.txt` file.
- **lychee** is installed by lychee-action, which pins its own lychee version.

Dependabot doesn't update the downloads. Check them when you update the actions.

## Exemptions and exclusions

Each exemption has a comment that says why it exists. Keep the lists short, and give the reason in the pull request that changes them.

### File length

`scripts/file-length-exemptions.txt` lists the files that may be over 500 lines. Only two kinds of file belong there: verbatim third-party texts, such as `LICENSE`, and generated files, such as the census data and `check-jsonschema.txt`. Add one path or shell glob per line, with a comment above it saying what the file is. The script warns about entries that match no file; remove them.

Any other file that grows past the limit must be split.

### Links

`lychee.toml` lists the links that aren't checked, as regular expressions in `exclude`:

- `hotstage.dev`, because the domain doesn't resolve yet. **Remove this exclusion once it does.**
- Placeholder links in the RFC template and the parity gap issue form.

To exclude a link, add a regular expression that matches only that link, with a comment saying why. Prefer fixing the link. Don't exclude a link because its site is slow or flaky: the retries and timeouts in `lychee.toml` handle that. Responses of 429 (Too Many Requests) are accepted, because they mean the page exists.

### Markdown, YAML and editorconfig rules

- `.markdownlint-cli2.jsonc` turns off or tunes the rules that don't fit the documents, each with a reason. Settings in `.github/.markdownlint-cli2.jsonc` apply on top of them to files under `.github/`.
- `.yamllint.yml` does the same for yamllint.
- `.editorconfig` asks for tabs in Go files, because `gofmt` indents with tabs. Everything else uses spaces.
- `.editorconfig-checker.json` excludes `LICENSE`, a verbatim third-party text, and `spikes/fast-vms/results/`, raw output written by the spike's scripts. Add other files to `Exclude` only if they are verbatim third-party texts or generated.
