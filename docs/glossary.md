# Glossary

Terms used across the conformance corpus, the parity specification and the fidelity report. Later documents use them with these meanings; where a document needs a term that isn't here, add it here.

GitHub's own terms (workflow, job, step, action, runner, matrix, artifact, annotation) keep GitHub's meanings, as in [GitHub's documentation](https://docs.github.com/en/actions).

| Term | Meaning |
| --- | --- |
| **Annotation** | A notice, warning or error attached to a job, with an optional file and position, as GitHub's check run annotations show it. A [signal](parity/units-and-signals.md#annotations) |
| **Baseline** | The set of reference runs an entry's local runs are compared with: usually 3 valid runs, at most 6. See [Baselines](parity/baselines.md) |
| **Base commit** | The commit a simulated push or pull request is compared with, chosen so that the workflow's path filters let the change through. See [Choosing the base commit](parity/runs.md#choosing-the-base-commit) |
| **Category** | The result a comparison gives a unit: match, mismatch, local error, unsupported, flaky, reference error or excluded. See [Results](parity/results.md#result-categories) |
| **Census category** | One of the categories of complaint in the [complaint census](research/complaint-census.md), such as `env-drift` |
| **Comparison** | Judging one entry's local runs against its baseline, under one spec version, giving every unit a category |
| **Corpus** | The fixed set of real public workflows that parity is measured on. See [corpus/README.md](../corpus/README.md) |
| **Covered job** | A job an entry includes, as its `jobs` field lists them, or every job when it says `all`. Other jobs are never run |
| **Declared difference** | A unit that Hotstage's fidelity report marked as **different**. See [The fidelity report's vocabulary](parity/results.md#the-fidelity-reports-vocabulary) |
| **Detail signal** | A signal about what a unit produced: outputs, annotations, artifacts, summaries, exit codes. Unstable values of it are masked |
| **Determinism class** | `time-dependent`, `external-content` or `moving-refs`, recorded in an entry's `determinism` field; an entry in none is deterministic. See [Determinism](parity/runs.md#determinism) |
| **Different** | Fidelity report term: Hotstage ran something but says its result may differ from GitHub's. Compared normally, as a declared difference |
| **Differ** | The tool that normalises and compares observations and assigns categories |
| **Emulated** | Fidelity report term: Hotstage provided its own stand-in for a GitHub service, such as the artifact service or the OIDC issuer. Compared normally |
| **Entry** | One workflow in the corpus, pinned to a commit, with the jobs and event it covers. Also the unit of comparison for a whole run. See [Entry](parity/units-and-signals.md#entry) |
| **Entry parity** | The parity rate over entry units; the recommended headline. See [The parity rate](parity/parity-rate.md#entry-parity) |
| **Entry-weighted job parity** | The mean, over entries, of each entry's share of matching jobs; the progress measure |
| **Excluded** | Category of an entry that is quarantined or retired, so not run |
| **Feature** | An id from [`corpus/features.yaml`](../corpus/features.yaml) naming something a workflow exercises, such as `matrix` or `services` |
| **Fidelity report** | The report every Hotstage run gives its user of what was emulated, skipped and different from GitHub. Its layout is for unit P2-13 |
| **Flaky** | Category of a unit whose outcome differs between GitHub's own reference runs, when every local result is one GitHub also gave. Left out of the parity rate |
| **GitHub-sized VM** | A job's virtual machine with the vCPUs and RAM of GitHub's standard hosted runner for public repositories with the same label. Only results from GitHub-sized VMs count toward targets. See [Measurement conditions](parity/targets.md#measurement-conditions) |
| **Indicative only** | A target subset with fewer than 30 entries: its rate is reported, but too few entries back it to read much into it |
| **Job key** | The name a job unit is paired by on both sides: its job path, and its matrix values as canonical JSON. See [Job](parity/units-and-signals.md#job) |
| **Judged unit** | A unit whose category is match, mismatch, local error or unsupported: the denominator of the parity rate |
| **Leg** | One job of an expanded matrix. Each leg is a job unit |
| **Local corpus runner** | The tool that runs corpus entries with Hotstage, for comparison |
| **Local error** | Category of a unit that the local side failed to complete for reasons of its own. Counts against the parity rate |
| **Local run** | A run of an entry by Hotstage, for comparison |
| **Masked value** | A detail value that differs between reference runs, and so isn't compared. See [Unstable values](parity/results.md#unstable-values) |
| **Match** | Category of a unit whose every compared signal agrees with the reference |
| **Met** | A target is met when it holds in the stated number of consecutive suite runs. See [How targets are measured](parity/targets.md#how-targets-are-measured) |
| **Mismatch** | Category of a unit with a confirmed difference in at least one compared signal |
| **Mode** | One of Hotstage's three ways of running: fast, full fidelity or hybrid ([charter](../CHARTER.md#design-principles)). Rates are per mode |
| **Nested virtualisation** | Running a virtual machine inside a job's virtual machine, as `/dev/kvm` on Linux or WSL 2 on Windows need. Jobs that need it are unsupported on hosts without it |
| **No fresh baseline** | Category of a volatile entry in a suite run that has no reference runs from the same day. Left out of the parity rate. See [No fresh baseline](parity/results.md#no-fresh-baseline) |
| **Normalisation** | Rewriting values that are expected to differ, such as ids and temporary names, into placeholders, on both sides. See [Normalisation](parity/normalisation.md) |
| **Outcome signal** | A signal that decides whether a unit behaved the same: the trigger decision, the job set, conclusions and the step sequence. Instability in one makes a unit flaky |
| **Parity rate** | Matched units divided by judged units, at one level. See [The parity rate](parity/parity-rate.md) |
| **Phase scope** | The latest phase that implements one of an entry's features, by the [feature-to-phase mapping](parity/targets.md#feature-to-phase-mapping); 3 for an entry with no features |
| **Platform notice** | An annotation GitHub adds about its own platform, such as a deprecation. Removed before comparison |
| **Prepared commit** | The commit both sides run: the pinned commit with only the covered jobs and the probe added. See [The prepared commit](parity/runs.md#the-prepared-commit) |
| **Primary reference run** | The first valid run of a baseline, whose run number, pull request number and merge commit the local run reuses |
| **Probe** | The step and job added to the prepared commit to record what GitHub's API doesn't expose, such as matrix values and outputs. See [The probe](parity/units-and-signals.md#the-probe) |
| **Quarantined** | An entry state: kept in the corpus but not run until a problem is fixed. See [`status`](../corpus/README.md#status) |
| **Reference collector** | The tool that runs entries on GitHub and records baselines (unit P3-03) |
| **Reference error** | Category of an entry whose baseline can't be trusted. Left out of the parity rate |
| **Reference host** | A machine that local runs are measured on for targets, matching the job's operating system and architecture. See [Reference hosts](parity/targets.md#reference-hosts) |
| **Reference cycle** | A day of reference runs on GitHub: a release cycle (a new baseline of every entry, for each Hotstage release) or a weekly sentinel cycle (one run of each deterministic entry, and a new baseline of each volatile one). See [Reference cycles](parity/runs.md#reference-cycles) |
| **Reference organisation** | The GitHub organisation where reference runs happen, `hotstage-reference`, holding nothing but corpus repositories, its profile and a smoke test. See [The reference organisation](reference-org.md) |
| **Reference run** | A run of an entry on GitHub, in the reference organisation |
| **Run identity table** | The values that identify a run on one side, such as its id and URLs, mapped to placeholders. See [N5](parity/normalisation.md#n5-run-identity) |
| **Service URLs** | The server, API and GraphQL URLs a run presents to the workflow. Replaced with placeholders on both sides by rule [N8](parity/normalisation.md#n8-service-urls) |
| **Signal** | One thing observed on both sides and compared, such as a job's conclusion. See [Signals](parity/units-and-signals.md#signals) |
| **Skipped** | Fidelity report term: Hotstage didn't run something GitHub would have. In a comparison, **unsupported**. (Not to be confused with GitHub's `skipped` conclusion, for a job or step whose condition was false) |
| **Slice** | The job units of one entry that run on one operating system or architecture, used to break the parity rate down by platform |
| **Suite run** | One local run of every active entry, in one mode, with one Hotstage version, compared against the stored baselines. It uses no GitHub volume |
| **System step** | A step the runner adds itself, such as `Set up job`. Part of the step sequence, but not a step unit |
| **Target** | A parity rate that Hotstage must reach over a named subset of the corpus, at a phase or for 1.0. See [Parity targets](parity/targets.md) |
| **Target subset** | The slices of the corpus a target applies to, such as the Linux x64 slices of entries in phase 3 scope |
| **Unit** | What a category is given to: an entry, a job (one per matrix leg) or a step |
| **Unobserved** | A signal whose route isn't available on a side for a unit. Unobserved on GitHub's side, it isn't compared |
| **Unsupported** | Category of a unit that Hotstage declared, during the run, it skipped because it can't run it. Counts against the parity rate |
| **Volatile entry** | An entry that is `time-dependent` or `external-content`: it gets a fresh baseline in every reference cycle, and is judged only in those cycles' suite runs; in other suite runs it has **no fresh baseline** and is left out of the rate |
| **x64-on-arm64 path** | How an x64 job runs on an arm64 host: `none`, `rosetta` (Rosetta user-space translation; counts as fast mode) or `emulation` (full x64 emulation; counts as full fidelity) |
