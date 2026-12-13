# Hotstage RFCs

An RFC (request for comments) is how Hotstage makes a significant decision in public. Someone writes a proposal, anyone can comment on it, and the maintainers decide, with the reasons written down.

This folder holds every RFC that has reached a decision. This document explains, step by step, how to write an RFC and take it through to a decision. The rules themselves are in [GOVERNANCE.md](../../GOVERNANCE.md#significant-changes-rfcs): what needs an RFC, the timelines, and how decisions are made. If this document and GOVERNANCE.md ever disagree, GOVERNANCE.md applies, and the difference is a bug to fix here.

## Contents

- [RFCs and ADRs](#rfcs-and-adrs)
- [When you need an RFC](#when-you-need-an-rfc)
- [Before you write: discuss the idea (optional)](#before-you-write-discuss-the-idea-optional)
- [Writing and submitting an RFC](#writing-and-submitting-an-rfc)
- [RFC states](#rfc-states)
- [Discussion](#discussion)
- [Final comment period](#final-comment-period)
- [Decision](#decision)
- [After the decision](#after-the-decision)
- [Changing an accepted RFC](#changing-an-accepted-rfc)
- [RFCs proposed as issues](#rfcs-proposed-as-issues)
- [Index](#index)
- [Acknowledgements](#acknowledgements)

## RFCs and ADRs

Hotstage has two kinds of decision documents. Keep them distinct.

| | RFC | Architecture decision record (ADR) |
| --- | --- | --- |
| What it is | A proposal for a significant change | A short, permanent record of one technical decision |
| When | Before the decision, to discuss it in public | When the decision is made |
| Length | As long as the proposal needs | One or two pages |
| Where | This folder | [`docs/adr/`](../adr/README.md) |
| Process | This document | [docs/adr/README.md](../adr/README.md) |

An accepted RFC often leads to one or more ADRs, which record the technical decisions it makes or leaves open. See [After the decision](#after-the-decision).

## When you need an RFC

[GOVERNANCE.md](../../GOVERNANCE.md#significant-changes-rfcs) lists the changes that need an RFC:

- changes to the [charter](../../CHARTER.md), including its scope;
- changes to the architecture;
- changes to the licence;
- changes to governance, including GOVERNANCE.md and the [code of conduct](../../CODE_OF_CONDUCT.md);
- changes to the [security policy](../../SECURITY.md);
- adding or changing telemetry (the charter requires an RFC for it); and
- adding a major dependency: one that the project could not easily replace, or that changes how Hotstage is built, licensed or distributed.

Everything else is a day-to-day change, decided on its pull request as set out in [Day-to-day changes](../../GOVERNANCE.md#day-to-day-changes). For example, these don't need an RFC:

- bug fixes, including fixes that bring Hotstage closer to GitHub's behaviour;
- tests, refactoring and documentation that don't change a rule;
- features that fit the charter's scope and the existing architecture; and
- dependencies that are not major.

If you're not sure whether a change needs an RFC, ask in an issue. A maintainer will decide. A maintainer may also ask for an RFC on a pull request that turns out to need one.

**Security exception.** If a fix for a vulnerability still under embargo needs a change that would normally need an RFC, maintainers may make the change without one, and open an RFC for it within 30 days after the vulnerability is disclosed. See [GOVERNANCE.md](../../GOVERNANCE.md#significant-changes-rfcs).

## Before you write: discuss the idea (optional)

You can test an idea before you write an RFC. Open an issue with the [feature request form](https://github.com/hotstage/hotstage/issues/new?template=feature_request.yml), describe the problem, and say that you are thinking of writing an RFC. Early discussion can show whether the idea fits the charter, whether it needs an RFC at all, and what questions the RFC must answer.

This step is optional. Time spent discussing in an issue doesn't count towards the RFC's discussion period.

## Writing and submitting an RFC

1. **Fork and clone** the [repository](https://github.com/hotstage/hotstage), and create a branch.
2. **Copy the template.** Copy [`docs/rfcs/0000-template.md`](0000-template.md) to `docs/rfcs/0000-short-title.md`. Use a short title in lowercase words joined by hyphens, such as `0000-local-oidc-issuer.md`. Keep `0000`: the RFC gets its number later (see [Decision](#decision)).
3. **Fill it in.** Follow the guidance in each section, then delete the guidance. In the front matter, set `status: draft` and `created:` to today's date. Keep each file at most 500 lines; put long supporting material, such as large examples, in a folder named after your file, such as `docs/rfcs/0000-local-oidc-issuer/`.
4. **Commit with a sign-off** (`git commit -s`), as set out in [CONTRIBUTING.md](../../CONTRIBUTING.md#dco-sign-off).
5. **Open a draft pull request** titled `RFC: <title>`. Tick "Allow edits by maintainers" so that maintainers can make the final edits described in [Decision](#decision). The pull request is where the RFC is discussed. Put its link in the `discussion:` field of the front matter.

A maintainer labels the pull request [`kind/rfc`](../../CONTRIBUTING.md#labels).

Your RFC is now in the **draft** state. It can change freely, and comments are welcome, but no timeline has started. When it is ready for discussion, follow [Discussion](#discussion).

## RFC states

| State | What it means | On GitHub | Set by |
| --- | --- | --- | --- |
| `draft` | Being written. No timeline has started. | Draft pull request | The author, when opening the pull request |
| `discussion` | Open for public discussion, for at least 14 days | Pull request ready for review | The author |
| `final-comment-period` | A maintainer has proposed a decision. Last comments, for at least 7 days. | Label [`status/final-comment-period`](../../CONTRIBUTING.md#labels) | A maintainer |
| `accepted` | The change can be made | Pull request merged | The maintainers' decision |
| `rejected` | The change will not be made | Pull request merged | The maintainers' decision |
| `postponed` | A good idea, but not now. It may be proposed again later. | Pull request merged | The maintainers' decision |
| `withdrawn` | The author withdrew it before a decision | Pull request closed, not merged | The author |
| `superseded` | An accepted RFC that a later accepted RFC replaces | File updated on `main` | The later RFC's pull request |

The RFC moves between states like this:

```text
draft -> discussion -> final-comment-period -> accepted -> (superseded)
              ^                  |          -> rejected
              |                  |          -> postponed
              +------------------+
          changed in substance: the final comment period starts again

Before the decision, the author can withdraw the RFC from any state: -> withdrawn
```

The `status:` field in the RFC's front matter always shows the current state. Whoever moves the RFC to a new state updates the field.

## Discussion

1. **Mark the pull request ready for review.** On the same day, set `status: discussion` and `discussion-started:` to that date, and push. The discussion period starts on that date and lasts at least 14 days.
2. **Anyone may comment.** Comment on the pull request, or on lines of the RFC. Keep comments on the proposal, and follow the [code of conduct](../../CODE_OF_CONDUCT.md).
3. **The author answers.** Update the RFC to answer the comments: change the design, add alternatives, or record open points in "Unresolved questions". Push the changes as new commits, so that reviewers can see what changed.

If the RFC needs rework too large to finish in discussion, you can convert the pull request back to a draft and set `status: draft`. When you mark it ready again, the 14 days start again from the new date.

The discussion period is a minimum, not a deadline. An RFC stays in discussion until discussion has settled. If no one has commented after the [response times](../../CONTRIBUTING.md#review) in CONTRIBUTING.md, add a comment to remind the maintainers.

## Final comment period

When discussion has settled, and at least 14 days after `discussion-started`, a maintainer proposes a decision. Anyone, the author included, can ask a maintainer to do so in a comment.

The maintainer:

1. posts a comment on the pull request in this form:

   ```text
   Proposed decision: accept | reject | postpone

   Reasons: <why, including how the main objections were answered>

   The final comment period starts now and lasts at least 7 days,
   until <date>. Comment before then if you disagree.
   ```

2. adds the `status/final-comment-period` label; and
3. sets `status: final-comment-period` and `fcp-started:` to the date of the comment, or asks the author to.

The final comment period starts with that comment and lasts at least 7 days.

- **If the RFC changes in substance** during the final comment period, the period starts again. The maintainer posts a new comment with the new date. Fixes that don't change the meaning, such as typos, don't restart it.
- **If the proposed decision changes,** for example from accept to postpone, the maintainer posts a new proposal and the period starts again.
- **If new problems are raised** that need more discussion, the maintainer can end the final comment period and return the RFC to `discussion`, removing the label.

While there is only one maintainer, the founding maintainer proposes every decision.

## Decision

At the end of the final comment period, the maintainers decide by consensus. If consensus fails, any maintainer can call a [vote](../../GOVERNANCE.md#voting). Changes to the charter, GOVERNANCE.md, the licence or the code of conduct need a two-thirds majority of all maintainers.

**Until there are three maintainers,** the founding maintainer decides, after the public discussion period, and records the reasons. With two maintainers, the founding maintainer first seeks the other maintainer's agreement and records it, or their disagreement. If the founding maintainer has a conflict of interest, they disclose it publicly, keep the public discussion open for at least 14 extra days, and record how they took it into account. See [Until there are three maintainers](../../GOVERNANCE.md#until-there-are-three-maintainers) and [Conflicts of interest](../../GOVERNANCE.md#conflicts-of-interest).

To record the decision, a maintainer, or the author at a maintainer's request:

1. **Writes the decision into the RFC,** in its "Decision" section: the outcome, the date, how it was reached (consensus, the result of a vote, or the founding maintainer's decision), and the reasons. Links the comment or vote where it was made.
2. **Updates the front matter:** `status:` to `accepted`, `rejected` or `postponed`, and `decided:` to the date.
3. **Numbers the RFC.** Its number is the pull request's number, written with four digits: pull request 42 becomes RFC 0042. Rename the file from `0000-short-title.md` to `0042-short-title.md`, and any supporting folder to match, and set `rfc:` to `"0042"`.
4. **Updates the [index](#index):** moves the RFC from "Pending" to "Decided".
5. **Posts the decision** as a comment on the pull request, with a link to the "Decision" section, and removes the `status/final-comment-period` label.
6. **Merges the pull request** with a rebase merge. Every RFC that reaches a decision is merged, whatever the outcome, so the record stays in the repository. Every commit, including the maintainer's, is signed off.

A rejected or postponed RFC can be proposed again later in a new RFC. The new RFC links the earlier one and says what has changed since.

**Withdrawing.** The author can withdraw an RFC at any time before the decision. Say so in a comment, with your reasons if you want to give them, and close the pull request. A maintainer adds it to the "Withdrawn" table in the [index](#index). A withdrawn RFC isn't merged; its pull request is the record.

## After the decision

An accepted RFC is a decision to make a change, not the change itself. After it is merged:

1. **Tracking issue.** A maintainer, or the author, opens an issue titled `Tracking: RFC 0042 <title>`, labelled `kind/rfc` and `status/accepted`. It lists the work needed and links each pull request as it lands. Put its link in the RFC's `tracking-issue:` field.
2. **Implementation.** The change is made in ordinary pull requests that link to the RFC and the tracking issue. They follow [Day-to-day changes](../../GOVERNANCE.md#day-to-day-changes). Anyone can implement an accepted RFC, not only its author.
3. **Decision records.** If the RFC makes or leaves open a technical decision that should be recorded permanently, write an [ADR](../adr/README.md) for each, with its `related-rfc:` field pointing to the RFC.
4. **Completion.** When the work is done, close the tracking issue. The RFC's state stays `accepted`.

If implementation shows that the design has to change, follow [Changing an accepted RFC](#changing-an-accepted-rfc).

## Changing an accepted RFC

An accepted RFC records a decision, so it isn't rewritten.

- **Corrections that don't change the meaning,** such as typos, broken links and filling in the `tracking-issue:` field, are made in an ordinary pull request. A maintainer decides whether a change alters the meaning. If in doubt, it does.
- **A change in substance needs a new RFC,** which goes through the whole process. If it replaces the old RFC entirely, it **supersedes** it. If it changes only part of it, it says which parts, and the old RFC stays accepted.
- **When the new RFC is accepted,** its pull request also updates the old RFC: for a replacement, `status: superseded` and `superseded-by:` the new RFC's number; for a partial change, a note at the top of the old RFC that links to the new one. The new RFC's `supersedes:` field names the old one. Update the [index](#index) in the same pull request.

## RFCs proposed as issues

Before this folder existed, GOVERNANCE.md allowed an RFC to be proposed as a GitHub issue whose title starts with "RFC:", following the same lifecycle. Such an issue maps onto this process as follows.

- **An issue that is still open** moves to a pull request. The author copies the template, fills it in from the issue, and links the issue in the `discussion:` field. Dates already reached in the issue carry over: if the issue was ready for discussion, set `discussion-started:` to that date, and if a final comment period had started, it continues. The issue is closed with a link to the pull request.
- **An issue that was already decided** stays the record of that RFC. Its number is the issue's number. A maintainer adds it to the [index](#index), linking the issue.

## Index

Live list of open RFCs: [pull requests labelled `kind/rfc`](https://github.com/hotstage/hotstage/pulls?q=is%3Apr+is%3Aopen+label%3Akind%2Frfc).

### Pending

RFCs in discussion or in their final comment period. A maintainer adds a row when an RFC enters discussion, and moves it to "Decided" when recording the decision.

| Pull request | Title | Authors | Discussion started |
| --- | --- | --- | --- |
<!-- | [#42](https://github.com/hotstage/hotstage/pull/42) | Local OIDC issuer | @handle | 2027-01-04 | -->

### Decided

Accepted, rejected and postponed RFCs, and accepted RFCs that were later superseded.

| RFC | Title | Status | Decided | Superseded by |
| --- | --- | --- | --- | --- |
<!-- | [0042](0042-local-oidc-issuer.md) | Local OIDC issuer | accepted | 2027-01-29 | | -->

### Withdrawn

| Pull request | Title | Withdrawn |
| --- | --- | --- |
<!-- | [#57](https://github.com/hotstage/hotstage/pull/57) | Short title | 2027-02-10 | -->

## Acknowledgements

This process draws on the structure of the [Rust RFC process](https://github.com/rust-lang/rfcs), Python's [PEP 1](https://peps.python.org/pep-0001/), Kubernetes [KEPs](https://github.com/kubernetes/enhancements/tree/master/keps) and the [Go proposal process](https://github.com/golang/proposal). Its text is Hotstage's own.
