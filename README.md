# Hotstage

A high-fidelity local runner for GitHub Actions workflows.

**Status: early planning (pre-alpha).** No code exists yet and there is nothing to install. The goals below describe what we intend to build, not what works today.

## Goals

- **The official runner, unmodified.** Jobs run on GitHub's own Actions runner, not a reimplementation.
- **A fresh VM per job.** Every job gets its own clean virtual machine, as on GitHub-hosted runners.
- **Linux, macOS and Windows jobs.** All three job platforms, not just Linux containers.
- **Measured parity.** How closely local runs match GitHub is measured by a conformance suite, never just claimed.
- **A fidelity report on every run.** Each run tells you where it may differ from GitHub.

## Links

- Website: <https://hotstage.dev>
- Charter: [CHARTER.md](CHARTER.md)
- Governance: [GOVERNANCE.md](GOVERNANCE.md)
- Code of conduct: [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
- Security policy: [SECURITY.md](SECURITY.md)
- Licence: [Apache License 2.0](LICENSE)

## Contributing

Hotstage uses the [Developer Certificate of Origin](DCO) (DCO); there is no CLA. Every commit must be signed off to certify that you have the right to submit it under the project's licence:

```sh
git commit -s
```

This adds a `Signed-off-by: Your Name <you@example.com>` line to the commit message. The DCO check runs on every pull request; a pull request with any commit that isn't signed off fails it and can't be merged into `main`.

See [CONTRIBUTING.md](CONTRIBUTING.md) for how to contribute, from reporting issues to opening pull requests.
