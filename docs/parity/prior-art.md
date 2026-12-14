# Prior art

Other projects have measured compatibility for years. This document records what each was studied for, what this specification takes from it, and what it deliberately does differently. The facts were checked against each project's pages on 2026-12-13; where a page couldn't be read, that is said.

## web-platform-tests

[web-platform-tests](https://web-platform-tests.org/) is the shared test suite of the web's browser engines.

**What it does.**

- **Two kinds of status.** Each subtest is `PASS`, `FAIL`, `TIMEOUT`, `NOTRUN` or `PRECONDITION_FAILED` (an optional feature isn't implemented), and each test file's harness separately is `OK`, `ERROR`, `TIMEOUT` or `PRECONDITION_FAILED` ([testharness API](https://web-platform-tests.org/writing-tests/testharness-api.html)). A broken harness is not a failing test.
- **Expectations outside the tests.** Expected results live in metadata files beside the tests, kept in version control, with conditions such as `if os == "mac": FAIL`. An intermittent result is written as a list, `expected: [PASS, TIMEOUT]`, whose first value is the usual outcome and the rest known intermittent ones ([expectation metadata](https://web-platform-tests.org/tools/wptrunner/docs/expectation.html)). `wpt update-expectations` writes them from recorded runs.
- **Stability checks by repetition.** `wpt run --verify` checks a test's stability by running it 10 times in a loop and 5 times with restarts; `--retry-unexpected` re-runs only the tests with unexpected results ([command-line arguments](https://web-platform-tests.org/running-tests/command-line-arguments.html)).
- **Interop scores.** The Interop dashboard scores each browser per focus area, and the overall score is the unweighted mean of the focus areas that count, published per browser per date ([interop 2026 README](https://github.com/web-platform-tests/interop/blob/main/2026/README.md); [wpt.fyi's interop data code](https://github.com/web-platform-tests/wpt.fyi/blob/main/webapp/components/interop-data-manager.js)). How a single test's score is derived from its subtests wasn't in the pages read.

**What this specification takes.**

- Errors of the harness kept apart from failures of the test: **local error** and **reference error** are categories of their own, not mismatches.
- The intermittent expectation list: a reference signal can have a *set* of values, and a local value in that set isn't a mismatch ([Comparing a signal](results.md#comparing-a-signal)).
- Re-running only what was unexpected: confirmation runs happen only after a difference ([The procedure](results.md#the-procedure)).
- Equal weight for groups, whatever their size: the entry-weighted job parity gives each entry the same weight, as Interop does each focus area.

**What it does differently.** Expectations aren't written by hand: GitHub's own runs are the expectation, recorded as baselines. And `PRECONDITION_FAILED` doesn't lower an Interop score, whereas an unsupported unit here counts against the parity rate, because a user can't tell "not implemented" from "doesn't work".

## test262

[test262](https://github.com/tc39/test262) is the conformance suite for ECMAScript.

**What it does** ([INTERPRETING.md](https://github.com/tc39/test262/blob/main/INTERPRETING.md)):

- Unless a flag says otherwise, each test runs twice, in non-strict and in strict mode, and each run is judged.
- A negative test states the `phase` (`parse`, `resolution` or `runtime`) and the error `type` it expects; throwing the wrong error, or at the wrong phase, fails it.
- Flags describe tests that need special handling, among them `non-deterministic`.
- When the instructions for running tests change in substance, the version in `package.json` changes.

[test262.fyi](https://test262.fyi/) publishes daily per-engine and per-feature results, but its page is drawn by a script, and its numbers and formula couldn't be read.

**What this specification takes.**

- Every expanded variant is a unit of its own: each matrix leg is a job unit.
- A failure is compared in detail, not just as "failed": the exit code and annotations are signals, so failing in a different way is a mismatch.
- A per-test flag for non-determinism: the corpus's [`determinism`](runs.md#determinism) field.
- A version for the rules of interpretation: the spec version.

## Kubernetes conformance

[Kubernetes conformance](https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/conformance-tests.md) certifies Kubernetes distributions.

**What it does.**

- The result is all or nothing per release: "a valid certification run may not skip any conformance tests", and reviewers check that all required tests are present and all pass. The evidence submitted is the raw test log and JUnit results ([instructions](https://github.com/cncf/k8s-conformance/blob/master/instructions.md)).
- A test is promoted to conformance only if it "runs consistently (e.g., no flakes), and has been running for at least two weeks". Tests can be demoted, even in released versions.
- Conformance is versioned: tests for release X.Y run from its release branch.

**What this specification takes.**

- All or nothing at the level users care about: an entry matches only if everything in it matches, and the entry parity rate is the headline.
- Skipping isn't passing: unsupported units count against the rate.
- Raw evidence is kept with every result: baselines keep raw observations and logs.
- An explicit process for unreliable tests: an entry flaky in 3 consecutive suite runs is proposed for quarantine, which the corpus records in `status` with a reason.

**What it does differently.** Kubernetes publishes no percentage, only pass or fail. Hotstage can't promise 100% (GitHub's behaviour isn't fully reproducible; see the [charter's hard limits](../../CHARTER.md#hard-limits)), so it measures a rate and publishes it with its counts.

## Runtime compatibility: Bun and Deno

Bun and Deno both run Node.js's own test suite to measure their compatibility with Node.js.

**What they do.**

- Deno publishes one headline: "As of Deno 2.8, over 75% of Node's own test suite passes in Deno", versioned by Deno release ([Deno's Node.js page](https://docs.deno.com/runtime/fundamentals/node/)).
- Bun publishes a status per Node.js module (fully implemented, partly implemented, not implemented), with the share of Node.js's tests that pass for some modules, such as 98% for `fs`, and says it runs Node.js's tests before every release ([Bun's Node.js API page](https://bun.sh/docs/runtime/nodejs-apis)). Many modules have a status but no percentage.

Deno's per-module viewer and [node.green](https://node.green/) couldn't be read.

**What this specification takes.**

- Measuring against tests the implementer didn't write: the corpus is real workflows, chosen before Hotstage exists.
- A headline plus a breakdown by area: the entry parity rate, plus rates by feature and by census category.
- A result per release: every suite run records the Hotstage version.

**What it does differently.** It publishes only measured numbers, always with their counts, and doesn't mix them with qualitative statuses, so that a reader can always tell a measurement from a claim ([charter, principle 3](../../CHARTER.md#design-principles)).

## Wine

Wine runs its own test suite on Windows and on Wine, and publishes results per commit at [test.winehq.org](https://test.winehq.org/data/).

**What it does.**

- Results are a grid: one row per commit, one column per platform, each cell summarising its runs, for example "3 test runs, 889 unit tests, 49 have errors". The headline ratio is test units with errors over test units.
- Known failures are marked in the tests. `todo_wine` marks a check expected to fail on Wine; if it passes, that counts as a failure, so a stale mark is noticed. `flaky` marks a check that fails intermittently; flaky failures are counted separately, and don't count as failures unless `WINETEST_REPORT_FLAKY` is set. `broken()` accepts a known misbehaviour on Windows itself ([wine/test.h](https://raw.githubusercontent.com/wine-mirror/wine/master/include/wine/test.h)).

**What this specification takes.**

- A stale declaration is an error: an over-declaration (a declared difference that matches) is reported, as `todo_wine`'s unexpected passes are ([The fidelity report's vocabulary](results.md#the-fidelity-reports-vocabulary)).
- Flaky results counted separately and always shown, never silently dropped.
- Tolerance for the reference's own inconsistency, as `broken()` tolerates Windows': [unstable values](results.md#unstable-values) on GitHub's side aren't held against Hotstage.
- Results by platform and by version: breakdowns by operating system, and a Hotstage version on every result.

**What it does differently.** Wine marks known failures in the tests. Here, nothing about expected differences is written into the corpus: Hotstage declares them in its fidelity report at run time, and the suite checks the declarations.
