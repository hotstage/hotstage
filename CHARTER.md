# Hotstage Charter

This charter sets out what Hotstage is for, how it will be built, and what it will not do. Hotstage is in early planning. Nothing described here exists yet unless it says so.

## Mission

Hotstage aims to let anyone run their existing GitHub Actions workflows on their own machine, unchanged, with results that match GitHub's. Where results don't match, Hotstage will say so plainly.

The goal is to end the commit, push and wait loop for workflow changes.

Hotstage builds on lessons from [nektos/act](https://github.com/nektos/act) and related projects. It aims to collaborate with them, not to compete.

## Design principles

1. **Run GitHub's official runner, unmodified.** Hotstage will not re-implement step execution. It will build only the parts GitHub doesn't publish.
2. **One fresh VM per job.** Each job will get its own virtual machine, as on GitHub-hosted runners. This removes port collisions on a shared network and the gaps that come from running jobs in containers only.
3. **Parity is measured, never claimed.** A conformance suite will run a fixed corpus of real public workflows both locally and on GitHub, and compare the results. The parity rate is the project's headline number.
4. **Every run reports its fidelity.** Each run will report what was emulated, what was skipped and what was different from GitHub.
5. **Modes with stated trade-offs.** Hotstage will offer three modes, each with its trade-offs written down:
   - **Fast:** a slim image and warm VMs.
   - **Full fidelity:** the full image and a fresh VM.
   - **Hybrid:** GitHub dispatches the job and issues real tokens, and the job runs locally.
6. **Open by default.** Open licence, open governance and open conformance data.

## Scope

Hotstage aims to cover:

- Linux, macOS and Windows jobs
- Service containers
- Artifacts
- Cache
- Secrets and variables
- Environments
- Reusable workflows
- OIDC
- Debugging tools
- Integrations with coding agents and editors

There is no deadline. Work is sequenced by dependency: each part is built when the parts it depends on are ready.

## Hard limits

Some things can't be done locally. Hotstage states them openly, along with what it will do instead.

| Limit | What Hotstage will do instead |
| --- | --- |
| Tokens signed by GitHub's OIDC issuer can't be minted offline. | A local OIDC issuer for development cloud accounts, and hybrid mode for real tokens. |
| macOS jobs need Apple hardware, and Apple's licence allows at most two macOS guests per Mac. | Run macOS guests on Mac computers, with a scheduler that queues jobs beyond two, and a remote executor so other machines can use a Mac on the network. |
| Windows images can't be redistributed. | A local image builder that works from installation media the user supplies. |
| Identical behaviour to GitHub can't be proven. GitHub's orchestration is closed and changes without notice. | Measured parity, nightly drift detection, and a fidelity report on every run. |

## Non-goals

- **Not a new CI system or a new workflow syntax.** Workflows run as written for GitHub.
- **Not a fork or modification of GitHub's runner.**
- **Not a replacement for GitHub-hosted CI.** Hotstage is for running and debugging workflows locally before you push.
- **No redistribution of macOS or Windows images.**
- **No macOS jobs on non-Apple hardware.**
- **Other forges' workflow dialects are not core scope.** This includes Gitea and Forgejo. They may be evaluated later as community extensions.

## Telemetry and privacy

Hotstage will collect no telemetry by default.

Any future telemetry must be opt-in and documented. It must first be proposed through a public RFC.

## How this charter changes

Changes to this charter go through a public RFC and need maintainer approval.

Until GOVERNANCE.md exists, the founding maintainer (@thomasbernier97) decides on changes. GOVERNANCE.md will define the process in detail.
