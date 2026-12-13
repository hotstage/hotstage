# Architecture decision records

An architecture decision record (ADR) is a short, permanent record of one technical decision: the problem, the options considered, the decision and its consequences. Together, Hotstage's ADRs explain why the project is built the way it is, so that people who join later don't have to guess or reopen settled questions.

This folder holds Hotstage's ADRs. This document explains when to write one, how to write it and how it is approved.

## Contents

- [ADRs and RFCs](#adrs-and-rfcs)
- [When an ADR is required](#when-an-adr-is-required)
- [Writing and submitting an ADR](#writing-and-submitting-an-adr)
- [Numbering](#numbering)
- [Statuses](#statuses)
- [Approval](#approval)
- [Accepted ADRs are not edited](#accepted-adrs-are-not-edited)
- [Index](#index)
- [Acknowledgements](#acknowledgements)

## ADRs and RFCs

| | RFC | ADR |
| --- | --- | --- |
| Purpose | Propose a significant change and discuss it in public before deciding | Record one technical decision once it is made |
| Scope | Can cover many decisions, and non-technical ones such as governance | Exactly one technical decision |
| Length | As long as the proposal needs | One or two pages |
| After the decision | Not rewritten; changed in substance only by a new RFC | Never edited, except its status and links; replaced by a new ADR |
| Process | [docs/rfcs/README.md](../rfcs/README.md) | This document |

An ADR doesn't replace an RFC. If a decision needs an RFC, as listed in [GOVERNANCE.md](../../GOVERNANCE.md#significant-changes-rfcs), the RFC must be accepted first. The ADR then records the decision and links the RFC. Many ADRs will come out of an accepted RFC: one for each technical decision it makes or leaves open.

## When an ADR is required

Write an ADR for a technical decision that is significant to Hotstage's architecture. A decision is significant if any of these is true:

- it would be hard or costly to reverse;
- it affects several parts of Hotstage, or how they work together;
- it chooses a technology, a major dependency, a protocol or a data format that other parts rely on;
- it sets a convention that future code must follow; or
- it settles a technical choice that an accepted RFC makes or leaves open.

An ADR isn't needed for decisions that are small, easy to reverse, temporary, or already fully recorded elsewhere, such as in an RFC that covers only that one decision.

A maintainer may ask for an ADR on a pull request that makes a significant decision without one. If you're not sure whether a decision needs an ADR, ask in the pull request or in an issue.

## Writing and submitting an ADR

1. **Copy the template.** Copy [`docs/adr/0000-template.md`](0000-template.md) to `docs/adr/NNNN-short-title.md`, where `NNNN` is the next number (see [Numbering](#numbering)) and the short title is a few lowercase words joined by hyphens, such as `0007-store-job-logs-as-json-lines.md`.
2. **Fill it in.** Follow the guidance in each section, then delete it. Set `status: proposed`. Keep it to one decision and one or two pages.
3. **Commit with a sign-off** (`git commit -s`), as set out in [CONTRIBUTING.md](../../CONTRIBUTING.md#dco-sign-off).
4. **Open a pull request** titled `ADR NNNN: <title>`. Link the related RFC or issue in the description. A maintainer labels it [`kind/adr`](../../CONTRIBUTING.md#labels).
5. **Answer review.** Update the ADR in the pull request.
6. **On approval,** set `status: accepted`, set `date:` to the day of approval, list the `deciders:`, and add the ADR to the [index](#index). The pull request is then merged.

If the decision is not accepted, the pull request is closed without merging, and its discussion is the record. Its number is not used.

An ADR can also be written for a decision made earlier, to record why things are as they are. It follows the same steps.

## Numbering

ADRs are numbered from 0001 upwards, with four digits, in the order they are merged. A number is never reused, even if its ADR is later deprecated or superseded.

Use the next number after the highest one on `main` when you open your pull request. If another ADR takes that number first, renumber yours before it is merged. `0000` is the template.

## Statuses

| Status | What it means | Set |
| --- | --- | --- |
| `proposed` | The decision is under review | In the pull request that adds the ADR |
| `accepted` | The decision is in force | When the pull request is approved, just before it is merged |
| `deprecated` | The decision no longer applies, and nothing replaces it, for example because the part it concerns was removed | In a pull request that says why |
| `superseded` | A later ADR replaces the decision | In the pull request that adds the later ADR |

Only accepted, deprecated and superseded ADRs are on `main`.

## Approval

An ADR is approved like any other pull request, as set out in [Day-to-day changes](../../GOVERNANCE.md#day-to-day-changes): the required checks pass, a maintainer approves it, and no maintainer or reviewer has an unresolved objection. Once there are two or more maintainers, the approving maintainer must not be the ADR's author. If an objection from a maintainer can't be resolved, any maintainer can call a [vote](../../GOVERNANCE.md#voting); until there are three maintainers, the founding maintainer decides, as set out in [Until there are three maintainers](../../GOVERNANCE.md#until-there-are-three-maintainers).

If the decision needs an RFC, the RFC must be accepted before the ADR is approved, and the ADR must not go beyond what the RFC decided.

The `deciders:` field lists the maintainers who approved the ADR, and the RFC's decision where there is one.

## Accepted ADRs are not edited

An accepted ADR is never edited, except to update its status and its links: `status:`, `date:`, `superseded-by:` and links to related records. Even a better explanation of an old decision goes into a new ADR, not the old one. This keeps the record of what was decided, when and why.

To change a decision, write a new ADR that supersedes the old one:

1. In the new ADR, set `supersedes:` to the old ADR's number and explain in "Context and problem" what has changed.
2. In the same pull request, set the old ADR's `status: superseded`, its `superseded-by:` to the new number and its `date:` to the day of approval.
3. Update both rows in the [index](#index).

If the decision needs an RFC to change, that RFC must be accepted first.

To deprecate an ADR without replacing it, open a pull request that sets `status: deprecated` and `date:`, and says why in its description. It is approved as set out in [Approval](#approval).

## Index

| ADR | Title | Status | Date | Related RFC | Superseded by |
| --- | --- | --- | --- | --- | --- |
<!-- | [0001](0001-short-title.md) | Short title | accepted | 2027-01-15 | [0042](../rfcs/0042-short-title.md) | | -->

## Acknowledgements

This format draws on Michael Nygard's [Documenting Architecture Decisions](https://www.cognitect.com/blog/2011/11/15/documenting-architecture-decisions) (2011, CC0 1.0) and on [MADR](https://adr.github.io/madr/) (MIT or CC0 1.0). Its text is Hotstage's own.
