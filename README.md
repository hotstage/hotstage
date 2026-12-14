# Hotstage

Hotstage is an open source, pre-alpha project to run GitHub Actions workflows on your own machine with measured fidelity. It plans to run GitHub's official [actions/runner](https://github.com/actions/runner), unmodified, in a fresh virtual machine for every job, on Linux, macOS and Windows. A conformance suite over real workflows will measure how closely local runs match GitHub. Every run will report what was emulated, skipped or different. Nothing works yet. Hotstage is not affiliated with or endorsed by GitHub, Inc.

**Status: pre-alpha.** No code exists yet and there is nothing to install. Everything below describes what we intend to build, not what works today.

## Goals

- **GitHub's official runner, unmodified.** Jobs will run on GitHub's own runner, not a reimplementation.
- **A fresh VM per job.** Every job will get its own clean virtual machine, as on GitHub-hosted runners.
- **Linux, macOS and Windows jobs.** All three job platforms, not just Linux containers.
- **Measured parity.** How closely local runs match GitHub will be measured by a conformance suite, never just claimed.
- **A fidelity report on every run.** Each run will tell you where it may differ from GitHub.

## Scope and limits

Some things can't be done on your own machine. Hotstage states them openly, with what it plans to do instead ([charter, hard limits](CHARTER.md#hard-limits)):

- **OIDC tokens.** Tokens signed by GitHub's OIDC issuer can't be minted offline. Hotstage plans a local OIDC issuer for development cloud accounts, and a hybrid mode, in which GitHub dispatches the job and issues real tokens, for workflows that need them.
- **macOS jobs.** macOS guests need Apple hardware, and Apple's licence allows at most two macOS guests per Mac computer. Hotstage won't run macOS jobs on other hardware.
- **Windows jobs.** Windows images can't be redistributed. Each user will build their own image locally, from installation media they supply.
- **Parity.** Identical behaviour to GitHub can't be proven, because GitHub's orchestration is closed and changes without notice. Parity can only be measured, and Hotstage will publish its measurements: see the [parity specification](docs/parity/README.md).

## FAQ

**Can I use Hotstage today?**
No. Hotstage is pre-alpha and nothing works yet. To follow or shape its design, see [Contributing](#contributing).

**How does Hotstage relate to act and wrkflw?**
Container-based tools such as [act](https://github.com/nektos/act) and [wrkflw](https://github.com/bahdotsh/wrkflw) are the quickest way to iterate on a workflow. Hotstage aims at what they can't cover: Windows and macOS jobs, a clean VM for every job, and a report of where a local run may differ from GitHub.

**Is Hotstage made or endorsed by GitHub?**
No. Hotstage is an independent open source project. It uses the names of GitHub's products only to say what it works with: see [Trademarks](#trademarks).

## Links

- Website: <https://hotstage.dev>
- Charter: [CHARTER.md](CHARTER.md)
- Governance: [GOVERNANCE.md](GOVERNANCE.md)
- Code of conduct: [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
- Security policy: [SECURITY.md](SECURITY.md)
- Licence: [Apache License 2.0](LICENSE)
- Third-party notices: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)
- Trademarks: [TRADEMARKS.md](TRADEMARKS.md)

## Contributing

Hotstage uses the [Developer Certificate of Origin](DCO) (DCO); there is no CLA. Every commit must be signed off to certify that you have the right to submit it under the project's licence:

```sh
git commit -s
```

This adds a `Signed-off-by: Your Name <you@example.com>` line to the commit message. The DCO check runs on every pull request; a pull request with any commit that isn't signed off fails it and can't be merged into `main`.

See [CONTRIBUTING.md](CONTRIBUTING.md) for how to contribute, from reporting issues to opening pull requests.

## Trademarks

Hotstage is not affiliated with or endorsed by GitHub, Inc., Apple Inc. or Microsoft. It uses their product names only to describe what Hotstage works with.

- GitHub and GitHub Actions are trademarks of GitHub, Inc.
- Apple, Mac, macOS and Xcode are trademarks of Apple Inc., registered in the U.S. and other countries and regions.
- Microsoft, Hyper-V, Visual Studio and Windows are trademarks of the Microsoft group of companies.

Other names may be trademarks of their respective owners. How the project uses these marks, and the policy for the Hotstage name, are in [TRADEMARKS.md](TRADEMARKS.md).
