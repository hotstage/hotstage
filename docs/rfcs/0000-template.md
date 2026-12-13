---
rfc: "0000"                  # Set to the pull request number when the RFC is decided.
title: "Short title"
authors:
  - "Your Name (@your-github-handle)"
status: draft                # draft | discussion | final-comment-period | accepted | rejected | postponed | withdrawn | superseded
created: YYYY-MM-DD          # The day you open the pull request.
discussion: https://github.com/hotstage/hotstage/pull/NNNN
discussion-started:          # YYYY-MM-DD: the day the pull request is marked ready for review.
fcp-started:                 # YYYY-MM-DD: set when a maintainer starts the final comment period.
decided:                     # YYYY-MM-DD: set when the decision is recorded.
tracking-issue:              # Link to the tracking issue, once the RFC is accepted.
supersedes:                  # Number of an RFC this one replaces, if any.
superseded-by:               # Number of a later RFC that replaces this one, if any.
---

# RFC 0000: Short title

<!--
How to use this template: see docs/rfcs/README.md.
Copy this file to docs/rfcs/0000-short-title.md. Replace each guidance note
(the quoted text under each heading) with your own text, then delete it.
If a section doesn't apply, keep the heading and say why in one sentence.
Keep the file at most 500 lines.
-->

## Summary

> One paragraph that explains the proposal to someone who hasn't read the rest. Say what changes, not why.

## Motivation

> What problem does this solve, and for whom? Give concrete use cases, say how the proposal fits the [charter](../../CHARTER.md), and list what is deliberately out of scope.

## Detailed design

> The proposal in enough detail for someone else to implement it and for reviewers to find its flaws. Cover how it interacts with the rest of Hotstage, its edge cases, and examples of what users will see.

## Effect on parity and the fidelity report

> How does this change what the conformance suite measures, and what each run's fidelity report says? Name anything that will be emulated, skipped or different from GitHub, and how the report will show it. If there is no effect, say why.

## Security and privacy considerations

> What new risks does this create, and how are they handled? Consider secrets and tokens, isolation between jobs and the host, network exposure, supply chain and the data the change collects or sends. Any telemetry must be opt-in, as the charter requires.

## Compatibility and migration

> What existing behaviour, workflows, configuration or processes does this change or break? Say how users or contributors move to the new way, and what happens to work already in progress.

## Drawbacks

> Why might we not do this? Include its costs: complexity, maintenance, performance, and the effort it asks of users and maintainers.

## Alternatives considered

> What other designs did you consider, and why did you choose this one? Always include doing nothing, and what happens if we do.

## Prior art

> What do GitHub, act and other tools or projects do about this problem? What can we learn from them, good and bad? Link your sources.

## Unresolved questions

> What must be settled before the decision, and what can wait until implementation? List questions raised in discussion that are still open.

## Future possibilities

> What natural extensions or later work could follow? This section is for context only: it is not a reason to accept the RFC.

## Decision

> Filled in by a maintainer when the decision is recorded: the outcome (accepted, rejected or postponed), the date, how it was reached (consensus, a vote, or the founding maintainer's decision) and the reasons, with a link to where it was made.
