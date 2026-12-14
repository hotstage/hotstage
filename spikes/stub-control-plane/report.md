# Report: a stub control plane for the unmodified runner (P1-02)

## 1. Summary

- **It works.** GitHub's runner 2.339.0, unmodified, ran every job in this
  report against `hsstub`, a Go server of about 2,300 lines with no
  dependencies outside the standard library. Jobs ran on fresh P1-14
  variant-A clones whose only route out was the stub.
- **No contact with GitHub during a run.** The guest's network is QEMU user
  mode with `restrict=on`: the one address it can reach, `10.0.2.100:443`, is
  forwarded to the stub's Unix socket. Probes after each job could not resolve
  or reach `github.com`, `codeload.github.com` or
  `broker.actions.githubusercontent.com`, nor connect to a GitHub IP address
  directly. The jobs, including `actions/checkout`, succeeded anyway.
- **All nine steps of the brief's section 4 passed.** One result (step 9)
  needed a second attempt to find out how to trigger the bug (section 9).
- **Clone request to first step: 3.13 s median, 3.50 s p95** with the
  `.runner` shape GitHub's JIT configs use. Leaving `ServerUrl` empty takes it
  to **2.05 s median, 2.21 s p95**, because the listener then skips its three
  `connectionData` calls and about a second of start-up work. Both beat
  P1-14's estimate of about 3.7 s.
- **The renew-path bug is real.** One failed `renewjob` is absorbed by the
  client's retries. Five failures in a row (about 40 s of outage) crash the
  renewal loop with a `NullReferenceException`. The listener then cancels a
  healthy job that still had about 9 minutes of lock left, and reports it as
  cancelled. Section 9 has a minimal reproduction. Not filed upstream.
- **The `*.localhost` trap is real, and only half of it bites.** The .NET
  runner honours the guest's `/etc/hosts` entry for `hotstage.localhost`.
  git and curl don't: libcurl maps every `*.localhost` name to loopback
  itself. A small forwarder on the guest's loopback port 443 fixes it.
- **No call the stub didn't expect.** Over 71 recorded jobs, every request
  matched a route; the catch-all `404` never fired.

## 2. Set-up

| Part | Choice |
| --- | --- |
| Runner | 2.339.0 linux-x64, unmodified, JIT config, ephemeral, `DisableUpdate` |
| Guest | P1-14 QEMU variant A clone: Ubuntu 26.04.1, kernel 7.0.0-44-generic, 4 vCPUs, 4 GiB |
| Host | 24 threads, 62 GiB. Load average 1.1 to 1.7 during the timed runs |
| Stub | `hsstub`, Go 1.27.5, one binary, no persistence; listens only on two Unix sockets |
| Network | QEMU `-netdev user,restrict=on,guestfwd=tcp:10.0.2.100:443-cmd:hsstub pipe guest.sock` |
| Name | `hotstage.localhost` over HTTPS, HTTP/1.1 only |
| CA | Throwaway ECDSA P-256, valid 72 h, name-constrained to `hotstage.localhost`, trusted only inside the guest |
| Job messages | The P1-01 `f02-run` job message as a template, with steps written by hand per case (no parser) |

`results/` holds the raw output of every run below: timings, the request log
slice for the run (method, path, status, sizes, timings, never a token or
signed URL), the stub's job record including the whole `completejob` body,
the runner's console output and network probes. In `batch` runs, several
jobs ran at once on one stub. Their broker, token and `connectionData`
requests carry no job id, so each file also lists those of the other jobs
that overlapped.

## 3. Endpoints, and calls the stub didn't expect

| Route | Auth checked | What it does |
| --- | --- | --- |
| `GET /_pipelines/_apis/connectionData` | none (as on GitHub) | The P1-01 fixture with every URL rewritten to the stub |
| `POST /_pipelines/_apis/oauth2/token` | RS256 client assertion | Verifies the runner's JWT, returns a 50-minute runner token |
| `POST`, `DELETE /_broker/session` | runner token | Session for the runner's own agent id |
| `GET /_broker/message` | runner token | Holds 50 s, then `202`; delivers `RunnerJobRequest` and `JobCancellation` |
| `POST /_broker/acknowledge` | runner token | Records the acknowledgement |
| `GET /_broker/_ws/ping.sock` | job token | WebSocket probe; answers pings, counts frames |
| `POST /_run/acquirejob` | runner token | Returns the job message; starts the stub's timeout timer |
| `POST /_run/renewjob` | job token | Returns `lockedUntil` (now + 10 min); can inject `500`s |
| `POST /_run/completejob` | job token | Stores the whole body, then revokes the job's tokens |
| `GET /_broker/health`, `/_token/ready`, `/_run/health` | none | The job's `ConnectivityChecks` |
| `POST /_results/twirp/...WorkflowStepsUpdate` | job token | Records step status |
| `POST /_results/twirp/results.services.receiver.Receiver/*` | job token | Signed upload URLs (`Get*SignedBlobURL`) and metadata (`Create*Metadata`) |
| `PUT /_blob/{job}/{name}` | HMAC-signed URL, expiry | Write-once log sink |
| `GET /_results/_ws/ingest.sock` | job token | Live-log WebSocket; stores every frame |
| `POST /actions/build/{plan}/jobs/{job}/runnerresolve/actions` | job token | Resolves `actions/checkout` at the one pinned commit |
| `GET /_codeload/{owner}/{repo}/tar.gz/{sha}` | Basic `x-access-token` | Serves the tarball fetched before the runs |
| `GET /{owner}/{repo}/info/refs`, `POST .../git-upload-pack` | Basic `x-access-token` | `git http-backend` over the local test repository |

Every token is checked: the runner's assertion against its own public key
(`aud`, `iss == sub`, lifetime, `jti` replay); the stub's own tokens by
signature, kind (runner or job) and expiry; job and git tokens by
constant-time comparison, and refused once the job completes. A request with
no or a wrong token gets `401` and a reason in the log, never the token.

**Unexpected calls: none.** No request in 71 recorded jobs fell through to
the `404` route. Things worth knowing that are not errors:

- At the end of every job the listener drops its `status=Busy` long poll
  mid-hold (logged as "client went away"), then deletes its session.
- The runner opens `ping.sock`, never sends a frame, and drops the TCP
  connection at job end (close code 1006). Its telemetry still reports
  `"connected":true`.
- For short jobs, the runner sends one `WorkflowStepsUpdate` with every step,
  about 1.05 s after the first step starts. For long jobs it sends one early
  update, about 0.4 s after the step starts, and another at the end.
- `codeload` is fetched with Basic `x-access-token:<github.token>` even though
  `runnerresolve` answers `authentication: null`, as P1-01 saw.
- No request carried `X-Is-Retry`. The only retries were of the injected
  `renewjob` failures, and those didn't carry it either.

## 4. TLS, host name and networking

**Name: `hotstage.localhost`.** Nothing outside the guest resolves it, and it
can never collide with a public name. Inside the guest:

1. `/etc/hosts` maps it to `10.0.2.100`, the QEMU `guestfwd` address.
2. A `systemd-socket-proxyd` socket unit listens on `127.0.0.1:443` and
   `[::1]:443` and forwards to `10.0.2.100:443`.

Step 2 is needed because of the `*.localhost` trap (RFC 6761). We tested
it on a clone with the forwarder stopped (`results/try-nofwd.json`):

| Client | Resolves `hotstage.localhost` to | Result |
| --- | --- | --- |
| glibc (`getent ahosts`) | `10.0.2.100`, from `/etc/hosts` | correct |
| .NET runner (listener, worker) | `10.0.2.100` | every runner call reached the stub |
| curl 8.18.0 | `::1`, then `127.0.0.1`, ignoring `/etc/hosts` | connection refused |
| git 2.53.0 (libcurl) | loopback, as curl | `actions/checkout` failed after 3 tries; job `failed`, 41 s |
| curl with `--resolve hotstage.localhost:443:10.0.2.100` | `10.0.2.100` | correct |

With the forwarder running, every client works and the job takes 5.8 s.

**TLS.** The stub serves HTTPS with a leaf certificate issued in memory at
start-up from a throwaway CA:

- ECDSA P-256, valid 72 hours, `pathlen 0`.
- A critical name constraint permits only `hotstage.localhost` and
  excludes every IPv4 and IPv6 address. A stolen CA key could sign nothing
  else that a client honouring constraints would accept.
- Trusted in the guest only: `update-ca-certificates` for OpenSSL, git and
  curl, and `NODE_EXTRA_CA_CERTS` in the runner's `.env` for Node actions.
  .NET reads the system store. The host never trusts it.
- HTTP/1.1 only (ALPN `http/1.1`, HTTP/2 off), so the two WebSockets can
  take over their connections. Nothing in the runner needed HTTP/2.

**Network.** QEMU user mode with `restrict=on` gives the guest no route
anywhere except `guestfwd` targets. Each guest connection to
`10.0.2.100:443` starts `hsstub pipe`, which joins it to the stub's Unix
socket. So the stub never listens on a TCP port, and only the guest (and the
driver, on a second socket) can reach it. No `tap` device, bridge, firewall
rule or sudo was needed. The cost is one short-lived `hsstub pipe` process
per guest connection, which made no visible difference here.

Nothing forced a fallback to plain HTTP.

## 5. GHES mode

`hotstage.localhost` is not one of the names `UrlUtil.IsHostedServer` treats
as GitHub (`github.com`, `*.ghe.com`, `*.ghe.localhost`, `github.localhost`),
so the runner runs in GHES mode. What changed, compared with P1-01's
github.com runs:

- **`server_url` is filled in.** With `github.server_url` dropped from the
  job message, the worker set it from `.runner`'s `GitHubUrl`
  (`JobExtension.cs:228`): `GITHUB_SERVER_URL=https://hotstage.localhost`.
  It does **not** derive `api_url` or `graphql_url`: with those dropped,
  `GITHUB_API_URL` and `GITHUB_GRAPHQL_URL` were unset. Send all three.
- **No hosted network check.** `CheckNetworkEndpoints` runs only for hosted
  servers (`JobServer.cs:81`), so it was skipped. Nothing tried to reach
  GitHub.
- **The runner says it is self-hosted:** `RUNNER_ENVIRONMENT=self-hosted`.
- Untested branches: the listener may fall back to the legacy message
  listener when not hosted (`Runner.cs:454`, only if the broker fails), and
  container and Node checks differ (`ContainerOperationProvider.cs:523`).
  No job here used containers.

None of it got in the way.

## 6. `connectionData` and `ServerUrl`

The listener connects to the legacy pipelines service only when `.runner`
has a `ServerUrl` that differs from `ServerUrlV2`
(`BrokerMessageListener.cs:126-132`). We ran hello world three ways, one at
a time:

| `.runner` `ServerUrl` | `connectionData` calls | Token exchanges | Requests | First step | Done |
| --- | --- | --- | --- | --- | --- |
| `https://hotstage.localhost/_pipelines/` (differs, as GitHub's JIT configs) | 3 | 2 | 31 | 3.02 s | 4.15 s |
| equal to `ServerUrlV2` | 0 | 2 | 28 | 2.08 s | 3.21 s |
| omitted | 0 | 2 | 28 | 2.05 s | 3.17 s |

Yes: the calls stop. With them gone, the runner also skips about 1 s between
the `connectionData` answers and the token exchange. Its log shows only
"VssConnection created" in that gap, with one-second timestamps. Outside the
legacy job path, which the V2 flow doesn't use, its other uses of that
connection are self-update and `RefreshConfig`. An ephemeral runner with
`DisableUpdate` needs neither.

## 7. Minimum job message

The `f02-run` template has 21 top-level fields and 55 variables, 41 of them
feature flags. We dropped each field or group from a hello-world job, and the
launch endpoint from a checkout job (37 runs, `results/ablation/`).

**The runner refused to run without:**

| Dropped | What happened |
| --- | --- |
| `plan` or `resources` | The **listener** crashes (`NullReferenceException` in `JobDispatcher.Run`), restarts itself, and goes back to listening. The job stays acquired and is never completed. The control plane has to time it out |
| `timeline` | Worker fails at once: `ArgumentNullException (Parameter 'Timeline')`; `completejob` `failed`, no steps |
| `contextData`, or `contextData.github` | Worker fails at once: `KeyNotFoundException: 'github'`; `completejob` `failed`, no steps |
| `variables`, or just `system.github.results_endpoint` | Job **succeeds**, but the runner sends no logs, no step updates and no live log: only `acquirejob`, `renewjob` and `completejob`. Silent loss, not a refusal |

**Not needed for these jobs** (the job succeeded and its logs arrived):
`billingOwnerId`, `defaults`, `environmentVariables`, `fileTable`,
`jobContainer`, `jobDisplayName`, `jobName`, `jobOutputs`,
`jobServiceContainers`, `lockedUntil`, `mask`, `requestId`, `snapshot`; every
`contextData` key but `github`; `github.server_url` (GHES fills it in);
every key of the `SystemVssConnection` endpoint's `data`, or `data` itself
(then no live log); the `system.runner.brokerwebsocketprobeurl` and
`system.orchestrationId` variables; the token variables (hello world never
uses the token); and all 41 feature-flag variables at once.

Fields that cases need beyond hello world:

| Case | Needs |
| --- | --- |
| checkout | `system.github.launch_endpoint`: without it, "Launch client is not initialized. Failed to resolve action download info." and the job fails. Not tested by dropping them, but used: `github.token` (tarball and git auth), `github.repository`, `github.sha` |
| outputs | `jobOutputs` with the template token; `completejob.outputs` then carries `greeting` |
| failure, cancellation | nothing extra; `if:` conditions are in the steps |
| timeout | nothing: `timeout-minutes` is enforced by the stub, not sent |

The job token must be a JWT: the listener reads `orch_id` from its claims
(`JobDispatcher.cs:111`).

## 8. Section 4 results

| Step | Test | Result |
| --- | --- | --- |
| 1 | Hello world | **Pass.** `completejob` `succeeded`; "hello from hotstage" in the live-log frames and the uploaded step log; `WorkflowStepsUpdate` received |
| 2 | Hello world plus `actions/checkout` | **Pass.** `runnerresolve` → tarball (476,180 bytes, Basic auth) → `info/refs` → `git-upload-pack` (protocol v2). Listing shows `README.md` and `hello.txt` at commit `a7c4259` |
| 3 | No GitHub contact | **Pass.** Both jobs succeeded (`results/hello-offline.json`, `checkout-offline.json`). Afterwards: `getent ahosts github.com` timed out, `curl https://github.com`, `codeload.github.com` and `broker.actions.githubusercontent.com` failed to resolve, `curl -k https://140.82.112.3` refused, `https://hotstage.localhost` answered |
| 4 | Failure | **Pass.** `completejob` `failed`; the failing step carries "Process completed with exit code 1."; the `success()` step was skipped and the `failure()` step ran |
| 5 | Output and warning | **Pass.** `completejob.outputs` = `{"greeting":{"value":"hello-from-hotstage"}}`; step 2 carries a `warning` annotation with title, `README.md` and line 1 |
| 6 | Cancellation | **Pass.** `JobCancellation` on the `Busy` poll 5 s into `sleep 300`; `completejob` `canceled` 13.6 s later; the `cancelled()` and `always()` steps ran |
| 7 | Server-side timeout | **Pass.** The stub's timer sent `JobCancellation` at 1 minute; `canceled` 13.7 s later, the same as step 6 |
| 8 | 10 runs on fresh clones | **Pass.** See "Clone timings" below |
| 9 | Renew-path bug | **Bug confirmed.** Section 9 |

The 13.6 s from cancellation to `completejob` is the runner's own sequence:
signal the step, wait for it, run the `cancelled()` and `always()` steps,
upload logs. The stub only has to send the message and wait.

### Clone timings

Ten hello-world jobs, one after another, each on a fresh clone of one parked
template. Times run from the driver's clone request (before the disk
reflink). "First step" is the runner's own `started_at` for the job's first
step, corrected by the measured guest clock offset (about −0.02 s);
"reported" is when its status reached the stub.

| `ServerUrl` | First step, median / p95 | Reported, median / p95 | Done, median / p95 | Load average |
| --- | --- | --- | --- | --- |
| differs (GitHub's shape) | **3.13 / 3.50 s** | 4.18 / 4.48 s | **4.26 / 4.55 s** | 1.09 to 1.61 |
| omitted | **2.05 / 2.21 s** | 3.11 / 3.27 s | **3.18 / 3.34 s** | 1.47 to 1.73 |

Where the time goes (medians, seconds after the clone request):

| Milestone | Differs | Omitted |
| --- | --- | --- |
| Identity hook done | 0.64 | 0.55 |
| Runner started | 0.86 | 0.77 |
| `connectionData` | 1.33 | n/a |
| First token exchange | 2.31 | 1.24 |
| Job message delivered | 2.39 | 1.33 |
| `acquirejob` | 2.50 | 1.44 |
| First step starts | 3.11 | 2.03 |
| First step reported | 4.18 | 3.11 |
| `completejob` | 4.25 | 3.18 |

P1-14 estimated about 3.7 s to the first step, from 2.65 s to "listening"
against github.com. The measured 3.13 s is lower mostly because the stub
answers in under a millisecond, where github.com takes a round trip. Leaving
`ServerUrl` empty saves another second. The job itself, from message to
`completejob`, takes under 2 s.

## 9. The renew-path bug

**What the code does.** In the run-service overload of
`JobDispatcher.RenewJobRequestAsync` (v2.339.0, `JobDispatcher.cs:748-852`),
`TaskAgentJobRequest request = null` is never assigned. When a renewal fails
with anything but a 404 after the first success, the `catch` block computes
`request.LockedUntil.Value + 5 min − now`, and that throws a
`NullReferenceException` inside the handler. The intended behaviour is to
keep retrying until the lock expires plus five minutes.

**First attempt (`results/renew-once.json`): one `500` is not enough.**
`RunServer.RenewJobAsync` wraps the call in `RetryRequest`: up to five
attempts, 5 to 15 s apart, for anything but a 404. One injected `500` was
retried 8 s later, succeeded, and the job finished `succeeded`.

**Second attempt (`results/renew-bug.json`): five in a row.** Renewals 2 to
6 answered `500`:

| t (s) | Event |
| --- | --- |
| 3.1 | renewal 1: `200`, locked until t + 600 |
| 63.1 to 101.4 | renewals 2 to 6: `500`; `RetryRequest` retries 4 times, then gives up |
| 101.4 | `JobDispatcher` "Catch exception during renew runner job"; the `NullReferenceException` is thrown from the handler; the renewal task faults |
| 101.4 | `RunAsync` sees the renewal task finish first and sends the worker a cancellation |
| 114.7 | Worker exits (code 103) and sends `completejob` `canceled` |
| 114.7 | Listener logs "Job sleep completed with result: Abandoned", then "Worker Dispatch failed with an exception": the same `NullReferenceException`, rethrown while it shuts down. It exits 0 |

So a healthy job with about 9 minutes of lock left is cancelled after about
40 s of control-plane errors (five failed attempts). Without the bug it would
have kept retrying until 5 minutes after the lock expired, about 14 minutes
after the first failure.

**Minimal reproduction.** Any server that speaks the V2 flow:

1. Give an ephemeral runner a job whose message has a `run_service_url`, and
   a step that sleeps for at least 2 minutes.
2. Answer the first `POST {run_service_url}renewjob` with `200` and a
   `lockedUntil` 10 minutes ahead.
3. Answer the next five `renewjob` calls with `500` and any body.
4. Expect: renewal keeps retrying until `lockedUntil` + 5 minutes. Observed:
   `NullReferenceException` at `JobDispatcher.RenewJobRequestAsync`, the
   worker cancelled, `completejob` `canceled`.

With this stub: `driver.py run sleep --sleep 300 --fail-renew 2
--fail-renew-count 5 --wait 450`. The fix would be one line: keep the
`LockedUntil` from the last successful `RenewJobResponse` and use it in the
`catch`.

Not filed upstream; that is Thomas's decision.

## 10. Recommendations

### P3-12 to P3-14, protocol server

- Write `.runner` with **`ServerUrl` empty** (or equal to `ServerUrlV2`). It
  saves three calls and about a second per job. Serve `connectionData`
  anyway, for runners configured by hand.
- Job tokens must be JWTs with `orch_id`. Keep runner and job tokens apart,
  and revoke the job token at `completejob`. That held throughout here.
- The job message must have `plan`, `resources` (with the
  `SystemVssConnection` endpoint), `timeline`, `contextData.github` and
  `variables` with `system.github.results_endpoint`. Validate these before
  queueing. A missing `plan` or `resources` crash-loops the listener and the
  job never completes; a missing results endpoint silently loses every log.
- Always send `github.server_url`, `api_url` and `graphql_url`. GHES mode
  fills in only the first.
- **Survive the renew bug.** Never answer `renewjob` with a non-404 error for
  more than about 30 s in a row: through a restart or deploy, answer from
  state that is still valid, or hold the request rather than fail it. Return
  a real 404 only when the job is truly gone.
- Expect each job's Busy poll to be dropped and its session deleted at the
  end. Treat a session with no poll for longer than the hold plus a margin as
  dead.
- Every handler here was written from the P1-01 fixtures. Keep them as
  contract tests for P3.

### P3-32, git endpoint

- `git http-backend` behind Basic `x-access-token:<github.token>` worked
  first time with protocol v2, `persist-credentials` and the checkout
  action's extraheader. Strip the `Authorization` header before running the
  backend, and pass it a clean environment, as the stub does.
- `actions/checkout` made no API calls for a plain checkout of the default
  ref. Other inputs (`fetch-depth: 0`, tags, LFS, submodules) are untested.
- Serve action tarballs from the same name. Only `codeload`-style paths were
  needed.

### P2-18, host name, TLS and CA

- Use `hotstage.localhost` with **both** an `/etc/hosts` entry and a loopback
  forwarder on port 443 (or an equivalent). The runner is fine without the
  forwarder; git, curl and anything built on libcurl are not.
- A per-installation CA, name-constrained to the one name with every IP
  range excluded, trusted only inside guests, worked for OpenSSL, .NET, git
  and Node (`NODE_EXTRA_CA_CERTS`). Nothing needed the host to trust it.
- QEMU user mode with `restrict=on` plus `guestfwd` to a Unix socket gives
  network isolation with no root, no tap devices and no firewall rules.
  Worth keeping unless jobs need general outbound access, which is a
  different design question.

### P3-09, server-side timeouts and cancellation

- `timeout-minutes` belongs to the server: start a timer at `acquirejob`
  and send `JobCancellation` on the runner's `Busy` poll when it fires. The
  runner does the rest and reports `canceled`.
- Allow about 15 s from `JobCancellation` to `completejob` (13.6 to 13.7 s
  measured for a `sleep` step, more for steps that ignore signals). Then
  stop renewing and, after the lock expires, destroy the VM.
- Time out jobs that are acquired but never complete: the malformed-message
  crash loop in section 7 leaves exactly that.
