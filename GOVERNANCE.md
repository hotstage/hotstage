# Hotstage governance

This document says who does what in Hotstage, how decisions are made, and how people take on and leave roles.

Hotstage is small today. It has one maintainer, the founding maintainer, and no releases. The rules below are written to work at that size and to scale as the project grows. Where a rule needs more people than the project has, it says what happens until then.

[CHARTER.md](CHARTER.md) sets out what Hotstage is for and what it will not do. This document sets out how the project is run. Where scope is concerned, the charter is the reference.

## Contents

- [Principles](#principles)
- [Roles](#roles)
- [Decision making](#decision-making)
- [Adding and removing maintainers](#adding-and-removing-maintainers)
- [Vendor neutrality](#vendor-neutrality)
- [Conflicts of interest](#conflicts-of-interest)
- [Project assets](#project-assets)
- [Releases](#releases)
- [Licensing](#licensing)
- [Security response](#security-response)
- [Code of conduct](#code-of-conduct)
- [Communication](#communication)
- [Changing this document](#changing-this-document)
- [Maintainers](#maintainers)

## Principles

- **Openness.** Anyone can take part, and anyone can earn every role in this document.
- **Transparency.** The project's work, its plans and the reasons for its decisions are public.
- **Decisions in public by default.** Decisions are made in GitHub issues, pull requests and RFCs. The only exceptions are security reports and code of conduct reports, which are handled privately to protect the people involved. Their outcomes are still recorded publicly, without confidential details.
- **Vendor neutrality.** No company or other organisation controls the project. Decisions are made on their merits, in the interest of the project and its users (see [Vendor neutrality](#vendor-neutrality)).
- **The charter defines scope.** [CHARTER.md](CHARTER.md) is the reference for what Hotstage aims to do and not do. Work outside it needs an RFC that changes the charter first.

## Roles

Hotstage has five roles. Contributor, reviewer and maintainer form a ladder: each step adds responsibilities and privileges to the one before. The founding maintainer is a maintainer with temporary extra duties. Emeritus recognises people who have left a role.

| Role | In short |
| --- | --- |
| Contributor | Anyone who takes part |
| Reviewer | A trusted contributor who reviews pull requests |
| Maintainer | Merges changes, makes decisions and votes |
| Founding maintainer | The maintainer who started the project, with temporary extra duties while the project is small |
| Emeritus | A former reviewer or maintainer |

People in every role follow the [code of conduct](CODE_OF_CONDUCT.md), and sign off their commits as set out in [CONTRIBUTING.md](CONTRIBUTING.md#dco-sign-off).

"Activity" in this document means any of the following in the project's repositories: commits, pull requests, reviews, issue or RFC comments, or work on security reports.

### Contributor

Anyone who opens an issue, comments, reviews, takes part in an RFC or sends a pull request is a contributor. Nothing is needed to become one.

- **Responsibilities:** follow the code of conduct and [CONTRIBUTING.md](CONTRIBUTING.md), including its policy on [using coding agents and AI tools](CONTRIBUTING.md#using-coding-agents-and-ai-tools).
- **Privileges:** open issues and pull requests, comment and review anywhere, propose RFCs, and be credited for their work.

### Reviewer

A reviewer is a contributor whom the maintainers trust to review pull requests carefully.

- **Responsibilities:**
  - review pull requests in their areas regularly, aiming for the response times in [CONTRIBUTING.md](CONTRIBUTING.md#review);
  - help triage issues; and
  - help new contributors.
- **Privileges:**
  - the Triage role on the project's repositories;
  - their approval counts as a review, but a maintainer's approval is still needed to merge (see [Day-to-day changes](#day-to-day-changes)); and
  - listed in the [Maintainers](#maintainers) section.
- **How to become one:** all of these:
  - activity in the project over at least 3 months;
  - at least 5 merged pull requests or accepted RFCs, as author or co-author;
  - at least 10 substantive reviews or RFC comments on other people's work; and
  - a maintainer who agrees to sponsor them.

  The sponsor, or the contributor themselves, opens a pull request adding them to the [Maintainers](#maintainers) section. It links to their work. Maintainers approve it by [lazy consensus](#day-to-day-changes) after 7 days. The pull request is merged unless a maintainer objects, giving reasons. If one does, the nomination is decided by a simple majority [vote](#voting). Until there are three maintainers, the founding maintainer decides after the 7 days and records the reasons in the pull request.

### Maintainer

Maintainers are responsible for the project as a whole.

- **Responsibilities:**
  - review and merge pull requests;
  - triage issues;
  - take part in RFCs, decisions and votes;
  - handle security reports, as set out in [Security response](#security-response);
  - enforce the [code of conduct](CODE_OF_CONDUCT.md);
  - uphold the charter and these rules, including [vendor neutrality](#vendor-neutrality) and [conflicts of interest](#conflicts-of-interest);
  - mentor reviewers and future maintainers; and
  - keep their GitHub account secure, including two-factor authentication.
- **Privileges:**
  - the Write role on the project's repositories, and the right to merge;
  - a vote in [decisions](#voting);
  - code owner in `.github/CODEOWNERS`;
  - access to private security reports; and
  - the right to cut [releases](#releases).
- **How to become one:** all of these:
  - a reviewer for at least 3 months;
  - activity in the project over at least 6 months;
  - at least 20 substantive reviews of other people's pull requests;
  - shown good judgement on the charter and the project's design; and
  - a maintainer who agrees to sponsor them. Once maintainers come from two or more organisations, the sponsor must work for a different organisation from the nominee.

  The full process is in [Adding a maintainer](#adding-a-maintainer).

### Founding maintainer

The founding maintainer is Thomas Bernier ([@thomasbernier97](https://github.com/thomasbernier97)), who started the project. The role cannot be earned or passed on.

The founding maintainer is a maintainer, with every responsibility and privilege of that role. While the project is small, they have these extra duties:

- **Decide while there are fewer than three maintainers.** Where this document needs a vote, the founding maintainer decides instead, after the public discussion period, and records the reasons. See [Until there are three maintainers](#until-there-are-three-maintainers).
- **Hold the project's assets** until other maintainers share access to them (see [Project assets](#project-assets)).

The first duty ends when the project has three maintainers. The founding maintainer then has one vote, like every other maintainer. The second ends when the [Project assets](#project-assets) goal is met.

### Emeritus

An emeritus reviewer or maintainer is someone who held the role and stepped down, or was moved to emeritus after a period without activity.

- **Responsibilities:** none.
- **Privileges:**
  - listed in the [Maintainers](#maintainers) section, to recognise their work;
  - no merge rights, votes or access to private reports; and
  - a quick way back: they ask in a pull request that restores their role, and maintainers approve it by lazy consensus after 7 days, without the usual criteria.

Someone removed for a code of conduct breach does not become emeritus.

## Decision making

### Day-to-day changes

Most changes are decided by lazy consensus on pull requests. A pull request is merged when:

- the required checks pass, including the DCO check;
- a maintainer has approved it; and
- no maintainer or reviewer has an unresolved objection.

An objection must give reasons, and the author or a maintainer must answer it. If an objection from a maintainer can't be resolved, any maintainer can call a [vote](#voting). An objection from a reviewer or contributor doesn't block a merge, but it must be answered before merging.

Once there are two or more maintainers, the approving maintainer must not be the pull request's author.

While there is only one maintainer, the founding maintainer may merge their own pull requests. Any that make a governance or policy change stay open for at least 48 hours first, so others can comment. Fixes for typos, broken links and broken builds, and security fixes, can be merged sooner. All other pull requests may be merged once every required check has passed and no review comment is unresolved.

A governance or policy change is a change to any of these:

- [CHARTER.md](CHARTER.md), this document, [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), [SECURITY.md](SECURITY.md), [LICENSE](LICENSE), [NOTICE](NOTICE) or [DCO](DCO);
- the policy sections of [CONTRIBUTING.md](CONTRIBUTING.md): [Pull requests](CONTRIBUTING.md#pull-requests) and [Licensing](CONTRIBUTING.md#licensing) (the contribution requirements), [DCO sign-off](CONTRIBUTING.md#dco-sign-off), and [Using coding agents and AI tools](CONTRIBUTING.md#using-coding-agents-and-ai-tools);
- the RFC and ADR process documents, [docs/rfcs/README.md](docs/rfcs/README.md) and [docs/adr/README.md](docs/adr/README.md); or
- the repository's rulesets and security settings.

Maintainers merge pull requests with rebase merges, so each commit lands on `main` as written.

### Significant changes (RFCs)

These changes need an RFC (request for comments):

- changes to the [charter](CHARTER.md), including its scope;
- changes to the architecture;
- changes to the licence;
- changes to governance, including this document and the [code of conduct](CODE_OF_CONDUCT.md);
- changes to the [security policy](SECURITY.md);
- adding or changing telemetry (the charter requires an RFC for it); and
- adding a major dependency: one that the project could not easily replace, or that changes how Hotstage is built, licensed or distributed.

If you're not sure whether a change needs an RFC, ask in an issue. A maintainer will decide.

An RFC is a pull request that adds a document to the `docs/rfcs/` folder, using the template there. How to write, submit and follow an RFC is set out in [docs/rfcs/README.md](docs/rfcs/README.md).

#### RFC lifecycle

1. **Draft.** The author opens the RFC as a draft. It can change freely, and discussion is welcome, but no timeline has started.
2. **Public discussion: at least 14 days.** The author marks the RFC ready for discussion. The 14 days start on that date, which the RFC records. Anyone may comment. The author updates the RFC to answer the comments.
3. **Final comment period: at least 7 days.** When discussion has settled, a maintainer proposes a decision (accept, reject or postpone) with reasons, in a comment. The final comment period starts with that comment. It restarts if the RFC changes in substance during it.
4. **Decision.** At the end of the final comment period, the maintainers decide by consensus, or by [vote](#voting) if consensus fails. The RFC is marked with its outcome:
   - **Accepted:** the change can be made.
   - **Rejected:** the change will not be made.
   - **Postponed:** a good idea, but not now. It may be proposed again later.

The decision and its reasons are written into the RFC. Every RFC that reaches a decision is merged into `docs/rfcs/`, whatever the outcome, so the record stays in the repository. RFCs proposed as issues before that folder existed are handled as set out in [docs/rfcs/README.md](docs/rfcs/README.md#rfcs-proposed-as-issues). An author can withdraw an RFC at any time before the decision.

An accepted RFC is a decision to make a change, not the change itself. The change is made in ordinary pull requests that link to the RFC.

**Security exception.** If a fix for a vulnerability that is still under embargo needs a change that would normally need an RFC, maintainers may make the change without one. They open an RFC for it within 30 days after the vulnerability is disclosed.

### Voting

Votes are a fallback, used when consensus fails or when this document requires one.

- **Who votes:** maintainers, including the founding maintainer. Each has one vote. Reviewers, emeritus members and contributors do not vote, but anyone can comment.
- **Calling a vote:** any maintainer can call a vote in the issue, pull request or RFC concerned. The vote stays open for at least 7 days, or until every maintainer has voted.
- **Voting:** maintainers vote yes, no or abstain, in a public comment. Votes on security matters, code of conduct matters and removals are private, and only the outcome is recorded publicly.
- **Quorum:** more than half of all maintainers must vote (abstaining counts as voting).
- **Simple majority:** more yes votes than no votes, among the votes cast. This applies unless the rule below or another part of this document says otherwise.
- **Two-thirds majority:** yes votes from at least two-thirds of all maintainers, not just those who voted. This is needed to change the [charter](CHARTER.md), this document, the licence or the [code of conduct](CODE_OF_CONDUCT.md), and to add or remove a maintainer.
- A tied vote fails.
- Maintainers with a [conflict of interest](#conflicts-of-interest) don't vote, and aren't counted when working out the quorum and the two-thirds majority.

The maintainer who called the vote records the result and its reasons where the vote took place.

### Until there are three maintainers

Voting needs at least three maintainers to work. Until there are three:

- The founding maintainer decides wherever this document needs a vote, after the public discussion period, and records the decision and its reasons where the discussion took place. This includes RFCs, nominations and changes to this document.
- If there are two maintainers, the founding maintainer seeks the other maintainer's agreement first, and records it, or their disagreement, alongside the decision.
- Every other rule, including the RFC timelines, still applies.

If the founding maintainer is no longer a maintainer and there are fewer than three maintainers, the remaining maintainers decide by consensus. If they cannot agree, nothing changes.

## Adding and removing maintainers

### Adding a maintainer

1. **Nomination.** A maintainer nominates a reviewer who meets the [criteria](#maintainer), in a pull request that adds them to the [Maintainers](#maintainers) section. The pull request links to their work and names their organisation. Reviewers may ask a maintainer to nominate them.
2. **Discussion: 7 days.** Maintainers discuss the nomination. Concerns about a person can be raised privately with the other maintainers first.
3. **Approval.** The nominee needs a two-thirds majority of all maintainers, given as approvals on the pull request. Until there are three maintainers, the founding maintainer decides after the 7 days and records the reasons.
4. **Acceptance.** The nominee approves the pull request to accept, and a maintainer merges it.
5. **Onboarding.** Within 7 days of the merge, a maintainer:
   - adds the new maintainer to the hotstage GitHub organisation, with the Write role on the project's repositories;
   - adds them to `.github/CODEOWNERS`;
   - gives them access to private security reports;
   - confirms they use two-factor authentication on GitHub; and
   - checks the [Project assets](#project-assets) goal, and adds them as an owner of assets where that is needed to reach it.

### Stepping down

A reviewer or maintainer can step down at any time. They tell the maintainers, hand over any work in progress where they can, and open a pull request that moves them to emeritus.

### Inactivity

A reviewer or maintainer with no activity for 6 months is contacted privately by a maintainer, who asks whether they want to stay. If they reply that they want to stay, nothing changes. If they agree to step down, or don't reply within 30 days, a maintainer opens a pull request that moves them to emeritus. It is merged after 7 days unless a maintainer objects.

### Removal

A reviewer or maintainer can be removed:

- for a breach of the [code of conduct](CODE_OF_CONDUCT.md), as an outcome of the enforcement process it sets out; or
- for misusing their access or acting against the project's interest.

Removal needs a two-thirds majority of all maintainers, not counting the person concerned or anyone with a conflict of interest. The vote is private. The outcome is recorded publicly, without confidential details. Until there are three maintainers, the founding maintainer decides. A report about the founding maintainer goes to GitHub, as set out in the [code of conduct](CODE_OF_CONDUCT.md#if-your-report-is-about-the-founding-maintainer).

### Removing access

When someone moves to emeritus or is removed, a maintainer removes their access within 7 days: organisation membership and repository permissions, `.github/CODEOWNERS` entries, access to private security reports, and any ownership of [project assets](#project-assets). Their entry in the [Maintainers](#maintainers) section is updated in the same pull request.

## Vendor neutrality

Hotstage aims to have maintainers from several organisations, so that no single organisation controls it.

- Every maintainer lists their organisation in the [Maintainers](#maintainers) section, or "independent". They update it within 30 days of any change.
- Once there are five or more maintainers, no single organisation may hold a majority of maintainer seats. A nomination that would break this rule is not accepted.
- If a change, such as a change of employer or a company merger, breaks this rule, no further maintainers from that organisation are added until it is restored. Within 90 days, the maintainers agree a plan to restore it and record it in a public issue.
- Maintainers act in the interest of the project and its users, not of their employer.

People who work for the same organisation count as one organisation for these rules, and so do organisations under common control.

## Conflicts of interest

A conflict of interest arises when a maintainer's personal, financial or employment interests could affect, or seem to affect, their judgement on a decision. Examples are a decision that mainly benefits or harms their employer, or a nomination of a close relative.

- **Disclosure.** Maintainers disclose a conflict of interest as soon as they are aware of it, in the discussion of the decision. If it can't be disclosed in public, they tell the other maintainers privately.
- **Recusal.** A maintainer with a conflict of interest may still comment, but does not vote or decide, and is not counted in the quorum.
- **While there is only one maintainer.** If the founding maintainer has a conflict of interest in a decision, they disclose it publicly, keep the public discussion open for at least 14 extra days, and record in the decision how they took the conflict into account.

Code of conduct reports have their own conflict of interest rules, in [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md#conflicts-of-interest).

## Project assets

The founding maintainer holds these assets on behalf of the project, and manages them under this document. Today they are:

| Asset | Held by |
| --- | --- |
| The [hotstage GitHub organisation](https://github.com/hotstage) | The founding maintainer (sole owner) |
| The hotstage.dev domain | The founding maintainer |
| The "hotstage" package name on PyPI | The founding maintainer |
| The "hotstage" package name on crates.io | The founding maintainer |
| The "hotstage" package name on npm | Not yet registered (pending) |

The goal is for at least two maintainers to hold owner access to each asset. Once maintainers come from two or more organisations, those two should be from different organisations. The founding maintainer adds a second owner to each asset within 30 days of the project gaining a second maintainer.

Until then, only the founding maintainer has access to these assets. If the founding maintainer becomes unable to act before then, no one else can manage them.

New assets, such as further package names, are added to this table when they are registered.

If Hotstage joins a neutral foundation, the maintainers intend to transfer these assets to it, on the terms agreed with that foundation. Joining a foundation is a governance change, and needs an RFC.

## Releases

Maintainers may cut releases. Hotstage has no releases yet.

Before the first release, a release process will be documented in the repository and linked from here. It will cover at least how versions are numbered, who approves a release, how artifacts are built and signed, and what the release notes contain, including every vulnerability the release fixes.

## Licensing

Hotstage is licensed under the [Apache License 2.0](LICENSE). Contributions are accepted under the same licence, with a [DCO](DCO) sign-off on every commit, as set out in [CONTRIBUTING.md](CONTRIBUTING.md#licensing). There is no contributor licence agreement (CLA), and no copyright assignment: contributors keep the copyright in their work.

A change of licence needs an RFC. It applies to contributions made after the change. Code contributed earlier remains available under the licence it was contributed under.

## Security response

Security reports are handled as set out in [SECURITY.md](SECURITY.md).

Today the founding maintainer handles every report alone. As maintainers join, a security response team will be formed:

- Every maintainer is a member, unless they choose not to be.
- When there are two or more members, each report is handled by at least two of them.
- Members are listed in [SECURITY.md](SECURITY.md#who-handles-reports).

## Code of conduct

Everyone in the project follows the [code of conduct](CODE_OF_CONDUCT.md). Maintainers enforce it, as set out there.

## Communication

The project communicates through:

- **GitHub issues:** bugs, ideas, questions and plans.
- **GitHub pull requests:** changes, and [RFCs](docs/rfcs/README.md).
- **RFCs:** significant changes, as set out in [Significant changes (RFCs)](#significant-changes-rfcs).

Decisions are recorded there. A decision reached anywhere else is not final until it is recorded on GitHub, with its reasons.

Private matters have their own channels: security reports through [SECURITY.md](SECURITY.md), and conduct reports through [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

There is no chat server, mailing list, forum or regular meeting yet. Any that are set up will be listed here.

## Changing this document

Changes to this document go through an [RFC](#significant-changes-rfcs) and need a two-thirds majority of all maintainers. Until there are three maintainers, the founding maintainer decides, as set out in [Until there are three maintainers](#until-there-are-three-maintainers).

Updates to the [Maintainers](#maintainers) section follow the processes above, not an RFC. Corrections that don't change the meaning, such as a fixed link or typo, can be made in an ordinary pull request.

## Maintainers

| Name | GitHub handle | Role | Organisation |
| --- | --- | --- | --- |
| Thomas Bernier | [@thomasbernier97](https://github.com/thomasbernier97) | Founding maintainer | Independent |

**Reviewers:** none yet.

**Emeritus:** none yet.
