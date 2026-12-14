# Spike: capture the runner protocol (P1-01)

This spike records what GitHub's official runner, v2.339.0, unmodified, exchanges with github.com during real jobs. It turns the recording into sanitised fixtures for later units:

- P1-02 builds a stub control plane from them.
- P1-16 uses the job messages (`AgentJobRequestMessage`) as the oracle for GitHub's parser.
- P3-12 to P3-14 implement the protocol server, and P3-33 replays the fixtures as a regression suite.

The findings are in [report.md](report.md). This is a throwaway prototype, not Hotstage code: nothing here is supported.

## What is here

| Path | What it is |
| --- | --- |
| [`cases/`](cases/.github/workflows) | The workflows and local actions pushed to the throwaway repository: the 10 feature cases and 14 orchestration cases. Each job's id starts with its case id (`f01`, `o03`). |
| [`tools/capture_addon.py`](tools/capture_addon.py) | mitmproxy addon. It writes every HTTP exchange and WebSocket message to raw JSON-lines files outside the repository. |
| [`tools/proxy.sh`](tools/proxy.sh) | Starts mitmdump, with one listener per runner slot and the spike's own CA. |
| [`tools/capture.py`](tools/capture.py) | The host driver. It boots the guest, trusts the CA inside the guest only, keeps each slot filled with a fresh JIT runner, and deletes the registrations and the VM at the end. |
| [`tools/guest/hs-slot`](tools/guest/hs-slot) | Starts one runner in the guest, behind its slot's proxy port. |
| [`tools/cases.sh`](tools/cases.sh) | Creates the throwaway repository, sets the dummy secret, dispatches, cancels and re-runs workflows, and archives the repository. |
| [`tools/sanitise/`](tools/sanitise) | The sanitiser, in Go. It turns raw flows into fixtures and runs the known-value check. |
| [`tools/scan.sh`](tools/scan.sh) | Runs both secret scans: the known-value check and gitleaks, and with `--history`, gitleaks over the branch history. |
| [`fixtures/`](fixtures) | Generated: one folder per job, plus `index.json` and `shared/`. See [Fixtures](#fixtures). |

## Method

1. **Throwaway repository.** A private repository, `hotstage/protocol-capture-spike`, holds `cases/` and a repository secret, `HOTSTAGE_TEST_SECRET`, with a random value. It is archived after the capture.
2. **Guest.** One cold-booted QEMU guest from the P1-14 base image ([`../fast-vms`](../fast-vms/README.md)): Ubuntu 26.04 with Docker and the runner unpacked. It uses QEMU's user-mode network, so no host network device is created and no step needs root.
3. **Runners.** Six slots. Each slot runs one ephemeral JIT runner at a time, in a fresh copy of the runner directory. When a runner finishes its job and exits, the driver registers a new one through `POST /repos/{owner}/{repo}/actions/runners/generate-jitconfig`.
   - The JIT config reaches the runner only through `ACTIONS_RUNNER_INPUT_JITCONFIG`. The runner reads, masks and removes that variable (`src/Runner.Listener/CommandSettings.cs` at v2.339.0). The config is never on a command line, in a log or in an error message.
4. **Proxy.** mitmdump listens on `127.0.0.1:18081` to `18086`, one port per slot, which the guest reaches as `10.0.2.2`. Each runner gets `https_proxy` and `http_proxy` for its slot, the variables GitHub documents for self-hosted runners behind a proxy.
   - The spike's CA is installed in the guest's system store, and `NODE_EXTRA_CA_CERTS` points Node actions at it. The CA is never installed on the host.
   - Docker image pulls go straight out from the guest's Docker daemon, not through the proxy.
5. **Attribution.** Each flow belongs to the runner that held its port at that moment, and each runner's job is named in its `acquirejob` response.
6. **Raw captures.** Raw flows, the dummy secret and every JIT config are written only to `~/hotstage-spike/protocol/raw/` (mode 0700, files 0600).
7. **Sanitising.** The sanitiser collects every credential before it writes anything:
   - Authorization, Cookie and Set-Cookie headers;
   - JWTs anywhere, and GitHub tokens;
   - JSON keys such as `access_token` and `AccessToken`, including the `k`/`v` pairs in `contextData`;
   - variables marked `isSecret`, and the job's `mask` hints;
   - form fields such as `client_assertion`;
   - SAS `sig` and other credential query parameters;
   - RSA parameters, every JIT config, and the dummy secret.

   It replaces each credential everywhere with a numbered, typed placeholder, so a fixture still shows where the same token is used twice. A JWT keeps its header and claims, without its signature and `jti`: `<JWT#12:{"typ":"JWT","alg":"RS256",…}.{claims}.signature-removed>`. Other examples are `<SAS-SIG#79>` and `<TEST-SECRET#1>`. URL paths, query parameter names, header names, JSON structure and key order are kept.
8. **Two scans**, by [`tools/scan.sh`](tools/scan.sh):
   - (a) The sanitiser's known-value check. No credential it found may appear in any output file: raw, base64, base64url or URL-encoded, nor any JIT config file. No output may still match a JWT, GitHub-token or SAS pattern.
   - (b) gitleaks over `spikes/protocol/`, and before pushing, over every commit on the branch.

## Versions

| Component | Version | How it was verified |
| --- | --- | --- |
| Runner | v2.339.0, tag commit `13844c3ec5197013b6e4d18e8931a5abaf4d6c37`, unmodified | `actions-runner-linux-x64-2.339.0.tar.gz` SHA-256 `f0838d46…4a1599`, as in the release notes |
| Guest | Ubuntu 26.04.1 LTS cloud image, kernel 7.0.0-44-generic, Docker 29.1.3, git 2.53.0 | `SHA256SUMS`, with its signature checked against key `D2EB 4462 6FDD C30B 513D 5BB7 1A5D 6C4C 7DB8 7C81` |
| QEMU | 11.1.4 (host package) | Not downloaded |
| mitmproxy | 12.3.1, Python 3.13.14, in a venv | Wheel SHA-256 `87afb808…bdb36a`, matching PyPI. Every dependency installed with `--require-hashes` from `uv pip compile --generate-hashes` |
| gitleaks | 8.30.1, official release binary | `gitleaks_8.30.1_checksums.txt` from the release |
| Go | 1.27.5 | SHA-256 `174b28ea…f88fff91` from `go.dev/dl/?mode=json` |

The REST calls follow the docs.github.com reference for API version `2026-03-10`, checked on 14 Dec 2026 before the calls were made.

## Run count

7 workflow runs out of the budget of 60: 6 dispatches and 1 re-run of failed jobs. 35 jobs ran on 41 JIT registrations; 6 were still idle when the capture stopped. Self-hosted jobs use no GitHub-hosted minutes.

| Run | Workflow | Result |
| --- | --- | --- |
| 49322501376 | `smoke.yml` | success |
| 49322584605 | `features.yml` | success |
| 49322591428 | `orchestration.yml` | failure: `o12` fails by design (see the report) |
| 49322598699 | `timeout.yml` | cancelled: `f09` hit `timeout-minutes: 1` |
| 49322603791 | `rerun.yml`, attempts 1 and 2 | failure, then success after "re-run failed jobs" |
| 49322611459 | `cancel.yml` | cancelled through the REST API |

Wall time, measured: the base image build took 99 s, the guest answered 11 s after QEMU started (cold boot), it trusted the CA 4 s later, and the six runners were registered and started one after another over the next 22 s, about 3.6 s each. Starting the slots in parallel would cut that to a few seconds. All 35 jobs finished within 5 minutes of the first dispatch. Sanitising takes 3.3 s and both scans 3.1 s.

## Fixtures

`fixtures/<job>/` holds one job, named after its display name, with `-attempt-2` for a re-run. `idle-runner/` is one runner that never got a job; its registration was deleted while it waited.

- `NNN-<endpoint>.json` is one HTTP exchange, in the order the requests started. It has the request (method, URL, headers, body) and the response (status, headers, body, time to respond). Bodies appear as `json`, `form`, `text`, `base64` or `omitted` (binary tarballs: size and SHA-256 only).
  - The `acquirejob` response body is in `job-message.json` in the same folder.
  - A body over 16 KiB is in `../shared/`, named by endpoint and content hash. It is stored once, however many runners received it.
- `NNN-<endpoint>-frames.jsonl` holds the WebSocket messages of the exchange with the same number, one per line.
- `job-message.json` is the full sanitised `AgentJobRequestMessage`, with its key order kept.
- `index.json` lists every folder with its case id, workflow, run id, attempt, the result the runner reported, and its runner.

Times are seconds after the runner started. The fixtures are generated: regenerate them, never edit them.

## Rerunning

Run this on a Linux host with KVM, QEMU, passt and mtools, after `../fast-vms/host/build-base.sh`. You also need `gh`, logged in with admin rights on the target organisation, and a private repository that doesn't exist yet. Install mitmproxy, Go and gitleaks as in [Versions](#versions), under `~/hotstage-spike/protocol/toolchain/`. Then run, from this folder:

```bash
py=~/hotstage-spike/venv/bin/python     # a venv's interpreter; standard library only
tools/proxy.sh 6 &                       # creates the CA on first start
tools/cases.sh create
$py tools/capture.py serve --slots 6 --minutes 120 &
tools/cases.sh dispatch smoke.yml        # then the other workflows; cancel.yml needs
tools/cases.sh cancel <run-id>           # a cancel once its job is running, rerun.yml
tools/cases.sh rerun <run-id>            # a re-run once attempt 1 has failed
touch ~/hotstage-spike/protocol/stop     # the driver deletes runners and the VM
go -C tools/sanitise build -o ~/hotstage-spike/protocol/toolchain/bin/sanitise .
~/hotstage-spike/protocol/toolchain/bin/sanitise -raw ~/hotstage-spike/protocol/raw -out fixtures
tools/scan.sh && tools/scan.sh --history
$py tools/capture.py cleanup             # expect 0 runners left
tools/cases.sh archive
```

Never point the driver at a repository that runs real workflows on self-hosted runners, or at the `hotstage-reference` organisation (the tools refuse it).
