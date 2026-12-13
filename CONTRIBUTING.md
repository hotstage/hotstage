# Contributing to Hotstage

Thank you for your interest in Hotstage. Everyone is welcome to take part.

Before you start, read:

- [CHARTER.md](CHARTER.md), for what Hotstage aims to do and its non-goals; and
- [GOVERNANCE.md](GOVERNANCE.md), for how the project is run and how decisions are made.

Everyone who takes part follows the [code of conduct](CODE_OF_CONDUCT.md).

## Where the project is now

Hotstage is in early planning (pre-alpha). No code exists yet, and there is nothing to install or run. There is one maintainer, the founding maintainer. See the [Maintainers](GOVERNANCE.md#maintainers) section of GOVERNANCE.md.

## The most useful contributions now

1. **Feedback on the charter and plans.** If a goal, principle, limit or non-goal in [CHARTER.md](CHARTER.md) looks wrong, unclear or missing, open an issue and say why.
2. **Real workflows that other tools get wrong.** Hotstage's parity will be measured against real workflows. If you have a workflow that [act](https://github.com/nektos/act) or a similar tool runs differently from GitHub, describe it in an issue (see [Reporting a workflow that runs differently](#reporting-a-workflow-that-runs-differently)).
3. **RFC discussion.** Significant decisions are made in public RFCs. Comment on open RFCs, especially from your own experience (see [Significant changes](#significant-changes)).

## Issues

Use [GitHub issues](https://github.com/hotstage/hotstage/issues) for bugs, ideas and questions.

**Never report a security vulnerability in an issue.** Follow [SECURITY.md](SECURITY.md) instead.

Before you open an issue, search the [open and closed issues](https://github.com/hotstage/hotstage/issues?q=is%3Aissue) to see whether it has already been raised. If it has, add your details to that issue instead of opening a new one.

Write in English. Use one issue for each problem or idea.

Open an issue with one of the [issue forms](https://github.com/hotstage/hotstage/issues/new/choose): **Bug report**, **Parity gap**, **Feature request**, or **Documentation, question or feedback**. Each form asks for the details listed below. Use the last one for documentation errors and gaps, questions, and feedback on the charter and plans.

### Reporting a workflow that runs differently

Use the **Parity gap** form. Include:

- **The workflow:** a link to it in a public repository, at a specific commit, or a minimal copy that shows the problem.
- **The tool:** its name and version, and how you ran it, including the command and options.
- **What happened:** what the tool did, with the relevant part of its output.
- **What GitHub does:** what the same workflow does on GitHub, ideally with a link to the run.
- **Your machine:** operating system and architecture, if they might matter.

Remove secrets, tokens and private data from anything you paste.

### Reporting a bug

Once Hotstage has code, use the **Bug report** form. A good bug report contains:

- the Hotstage version, or the commit you built from;
- your operating system and architecture;
- the steps to reproduce the bug, as short as you can make them;
- what you expected to happen, and what happened instead; and
- the relevant logs or output, with secrets removed.

### Requesting a feature

Use the **Feature request** form. A good feature request contains:

- the problem you want solved, and who has it;
- the solution you suggest;
- the alternatives you considered; and
- how it fits the [charter](CHARTER.md).

A request outside the charter's scope needs an RFC that changes the charter (see [Significant changes](#significant-changes)).

### Labels

Maintainers and reviewers label issues and pull requests; today that is the founding maintainer. The issue forms add a `kind/` label and `status/needs-triage` for you. Each issue or pull request has one `kind/` label, and as many `area/` labels as apply.

| Group | Labels | Meaning |
| --- | --- | --- |
| `kind/` | `bug`, `feature`, `parity-gap`, `docs`, `rfc`, `adr`, `chore` | What the issue or pull request is. `parity-gap` is a workflow that runs differently locally than on GitHub. `docs` also covers questions and feedback. `rfc` and `adr` mark [RFC](docs/rfcs/README.md) and [ADR](docs/adr/README.md) pull requests, and RFC tracking issues. |
| `area/` | `governance`, `conformance`, `orchestrator`, `protocol`, `vm`, `images`, `services`, `identity`, `cli`, `docs-site`, `release` | The part of the project it concerns. Each label's description on GitHub says what it covers. |
| `priority/` | `critical`, `high`, `medium`, `low` | How soon it should be dealt with. Set during triage. |
| `status/` | `needs-triage` | Not yet looked at by a maintainer or reviewer. |
| | `needs-info` | Waiting for more information from the person who opened it. |
| | `accepted` | Agreed as worth doing; a pull request is welcome. On a tracking issue, the RFC was accepted. |
| | `blocked` | Can't move until something else is done. The issue or pull request says what. |
| | `final-comment-period` | An RFC in its [final comment period](docs/rfcs/README.md#final-comment-period). |
| Newcomers | `good first issue`, `help wanted` | A good first contribution, or an issue where help is welcome. GitHub lists issues with these labels to new contributors. |

The full list, with descriptions, is on the [labels page](https://github.com/hotstage/hotstage/labels).

## Pull requests

1. **Open an issue first for non-trivial work,** and wait for a maintainer to agree with the approach. This saves you from doing work that can't be accepted. Small fixes, such as typos and broken links, don't need an issue.
2. **Keep it small and focused.** One pull request makes one change. Split unrelated changes into separate pull requests.
3. **Keep every file at most 500 lines.** This applies to every handwritten file, whatever its type. Split longer content into well-named files. Verbatim third-party texts, such as licences, and generated files are exempt. CI enforces this limit. Exempt files are listed, with reasons, in [`scripts/file-length-exemptions.txt`](scripts/file-length-exemptions.txt).
4. **Describe it clearly.** Say what the pull request changes and why. Link the issue it addresses, for example "Fixes #123" or "Refs #123".
5. **Sign off every commit,** as set out in [DCO sign-off](#dco-sign-off). The DCO check fails otherwise, and the pull request can't be merged.
6. **Keep it up to date by rebasing,** not by merging `main` into your branch:

   ```sh
   # Once per clone: git remote add upstream https://github.com/hotstage/hotstage.git
   git fetch upstream
   git rebase upstream/main
   git push --force-with-lease
   ```

7. **Respond to review.** Push changes as new commits while the review is in progress if that helps reviewers. Before the merge, tidy your branch so that each commit is one logical change with a clear message.

Open a draft pull request if you want early feedback.

Every pull request runs the checks described in [docs/ci.md](docs/ci.md). Run them locally before you push.

Maintainers merge pull requests with rebase merges. Each of your commits lands on `main` as you wrote it, so every commit must stand on its own and be signed off. The rules for merging are in [GOVERNANCE.md](GOVERNANCE.md#day-to-day-changes).

## Commit messages

- Start with a subject line of at most 72 characters, in the imperative mood: "Add the fidelity report", not "Added" or "Adds".
- Leave a blank line after the subject.
- In the body, explain why the change is needed, and anything a reviewer wouldn't see from the change itself. Wrap lines at 72 characters.
- Reference related issues in the body, for example "Refs #123".
- Make one logical change per commit.
- End with your `Signed-off-by` line (see [DCO sign-off](#dco-sign-off)).

For example:

```text
Explain how to report a workflow that runs differently

New contributors asked what details a parity report needs. List
them in CONTRIBUTING.md so that reports can be reproduced without
a round of questions.

Refs #123

Signed-off-by: Your Name <you@example.com>
```

## DCO sign-off

Hotstage uses the [Developer Certificate of Origin](DCO) (DCO), version 1.1. There is no contributor licence agreement (CLA).

By signing off a commit, you certify the statements in the [DCO](DCO). In short, you certify that:

- you wrote the contribution, or otherwise have the right to submit it under the project's open source licence;
- if it is based on someone else's work, that work is under a compatible open source licence that lets you submit it; and
- you understand that the contribution, and your sign-off with your name and email address, are public and will be kept permanently.

The [DCO](DCO) file is the full text. It is also published at [developercertificate.org](https://developercertificate.org/).

### How to sign off

Add `-s` to `git commit`:

```sh
git commit -s
```

This adds a line like this to the end of the commit message:

```text
Signed-off-by: Your Name <you@example.com>
```

Git takes the name and email address from your `user.name` and `user.email` settings. The DCO check needs the sign-off to match the commit's author name and email. Use a name you are known by; it does not have to be your legal name. Anonymous contributions can't be accepted.

### Signing off automatically

Git has no setting that signs off every commit. To do it automatically in your clone, add a `prepare-commit-msg` hook:

```sh
cat > .git/hooks/prepare-commit-msg <<'EOF'
#!/bin/sh
# Add a Signed-off-by trailer to every commit message, once.
SOB="Signed-off-by: $(git config user.name) <$(git config user.email)>"
git interpret-trailers --in-place --if-exists doNothing --trailer "$SOB" "$1"
EOF
chmod +x .git/hooks/prepare-commit-msg
```

The hook adds the line only if it isn't there already, so `git commit -s` still works as before. Hooks are not copied when you clone, so set it up in each clone.

### Fixing a missing sign-off

If the DCO check fails, add the missing sign-offs and force-push your branch.

For the last commit only:

```sh
git commit --amend --no-edit -s
git push --force-with-lease
```

For every commit on your branch:

```sh
git fetch upstream
git rebase --signoff upstream/main
git push --force-with-lease
```

`git rebase --signoff` adds a sign-off to every commit on your branch that comes after `main`. Replace `upstream/main` with `main` if your local `main` is up to date.

## Using coding agents and AI tools

You may use coding agents and AI tools when you contribute. These rules apply to every contribution, including issues, comments, reviews, pull requests and RFCs, and to people in every role, maintainers included.

- **You are responsible for what you submit.** You are fully responsible for every change you submit, however it was produced. Before you submit it, review it and understand it. You must be able to explain it and to maintain it. It is held to the same standard as any other contribution.
- **Only a person can sign off.** A [DCO sign-off](#dco-sign-off) is a personal certification, made by a person. Sign off only work you have the right to submit, whatever tools helped produce it.
- **No automated tool attribution.** Don't add automated tool attribution, such as `Co-Authored-By` trailers or "generated with" footers, to commits or pull requests. You may mention tool use in a pull request description if it helps reviewers, but you don't have to. If a reviewer asks how a change was produced, answer honestly.
- **Keep secrets out of third-party tools.** Never paste secrets, credentials or details of an undisclosed vulnerability into a third-party tool. Undisclosed vulnerabilities are handled only as set out in [SECURITY.md](SECURITY.md).
- **Low-effort contributions may be closed.** Maintainers may close issues and pull requests that are low-effort, unreviewed or bulk-generated, without a detailed review.
- **Maintainers answer for their agents.** A maintainer who lets an agent act under their account is accountable for everything it does there, as if they had done it themselves.

## Review

Reviewers check that a change:

- fits the [charter](CHARTER.md) and doesn't need an RFC that hasn't been accepted;
- does what its description says, and nothing unrelated;
- is correct, clear and as simple as it can be;
- uses the same terms as the rest of the project's documents, and updates any documents it affects;
- includes nothing whose licence is incompatible with the project's; and
- has clean commits, each one signed off, with messages that follow [Commit messages](#commit-messages).

These are the response times we aim for. They are goals, not promises: today one maintainer reviews everything.

| What | Goal |
| --- | --- |
| First response to a new issue | Within 14 days |
| First review of a pull request | Within 14 days |
| Follow-up review after you push changes | Within 7 days |

If you've had no response after these times, add a comment to the issue or pull request to remind us. That is welcome, not rude.

## Significant changes

Significant changes, such as changes to the charter, architecture, scope, licence, governance, security policy or telemetry, or a major new dependency, need an RFC. The full list, the process and its timelines are in [GOVERNANCE.md](GOVERNANCE.md#significant-changes-rfcs).

How to write, submit and follow an RFC, step by step, is in [docs/rfcs/README.md](docs/rfcs/README.md). Technical decisions are recorded as architecture decision records, as set out in [docs/adr/README.md](docs/adr/README.md).

## Documentation style

- Write in plain language, with short sentences.
- Use British or Canadian spelling: "licence" (noun), "behaviour", "organisation", "programme".
- Use the terms from [GOVERNANCE.md](GOVERNANCE.md) for roles and processes, such as "maintainer", "founding maintainer" and "RFC".
- Say what exists today, and mark plans as plans.

## Licensing

Hotstage is licensed under the [Apache License 2.0](LICENSE). By signing off your commits under the [DCO](DCO), you submit your contributions under that licence. You keep the copyright in your contributions; there is no copyright assignment.

If your contribution includes material you didn't write, say so in the pull request: what it is, where it comes from and its licence. Keep its copyright and licence notices. Its licence must be compatible with Apache-2.0.

## Code of conduct

Everyone who takes part in Hotstage follows the [code of conduct](CODE_OF_CONDUCT.md). To report a breach, email conduct@hotstage.dev, or see [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md#hotstage-reporting-and-enforcement) for other options.

## Security

Report security vulnerabilities privately, as set out in [SECURITY.md](SECURITY.md). Never use issues or pull requests for them.

## Development setup

This section will be filled in once the implementation language is chosen.
