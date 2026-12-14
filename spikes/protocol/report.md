# Report: the runner protocol, observed (P1-01)

Runner v2.339.0, unmodified, against github.com, captured on 14 Dec 2026 through mitmproxy, as described in [README.md](README.md). Every claim below cites a fixture under [`fixtures/`](fixtures), the runner source at the v2.339.0 tag (commit `13844c3`, paths relative to the actions/runner repository), or both. "R01" and "R02" are the research notes this spike checks.

See also: [runner-server-notes.md](runner-server-notes.md), what runner.server, a third-party Actions control plane, teaches about the runner and protocol, and where Hotstage must do better (P1-03).

## 1. Summary

- **The broker flow matches R01 in outline: session, long-poll, acknowledge, acquire, renew, complete.** The details differ:
  - An idle poll returns `202` after about **65 s**, not 50 s (`idle-runner/006`).
  - Cancellation and the job timeout arrive as the **same** `JobCancellation` broker message. GitHub's server enforces `timeout-minutes`; the runner never sees it.
  - The listener still makes three `_apis/connectionData` calls and two OAuth token exchanges per runner. That is because the JIT `.runner` sets a `ServerUrl` that differs from `ServerUrlV2`, so the listener also connects to the pipelines service.
- **Two endpoints R01 doesn't list:**
  - a broker WebSocket probe (`wss://broker…/_ws/ping.sock`), opened by the worker with the job token, which never affects the job;
  - unauthenticated connectivity checks (`/health`, `/ready`, `/_dns`), listed by the server in `SystemVssConnection.data` and reported back in `completejob.telemetry`.
- **Which token goes where:**
  - The broker endpoints and `acquirejob` use the runner's OAuth token. `renewjob`, `completejob`, launch, Results and the probe use the **job** token.
  - `connectionData` and the token endpoint send no Authorization header.
  - Action tarballs from codeload use **Basic** authentication, and the job variable `actions_use_bearer_token_for_codeload` is `false`.
- **The server sends templates and the runner evaluates them.** Job `container` (even from `matrix`), `services`, the environment URL, `env` and step `if` all arrive as unevaluated template tokens or condition strings. The server *does* evaluate job `if` and `runs-on`, expands `fromJSON` matrices and `parallel:` groups, and drops job `timeout-minutes` and `continue-on-error` from the message.
- **Secrets travel as variables**, marked `isSecret: true`. A secret reaches only the jobs that reference it. There is no `secrets` key in `contextData`.
- **A step `env` error is not shielded by `if: false`.** The runner evaluates step `env` before `if`, so the step fails and the job fails (`o12`).
- **Source re-read:** every file R01 and R02 cite is byte-identical at the v2.339.0 tag and at `main` (`75697f7`), so nothing they read at `main` changes at the tag. The re-read turned up one probable runner bug, in `renewjob` error handling (section 4, R01 item 8).

## 2. Confirmed endpoint table

Auth is what the captured request carried:

- **Runner OAuth** is the JWT from the token exchange, with `scp: ActionsRuntime.RunnerListen:{pool} Framework.GenericRead Identity.ReadRefs LocationService.Connect`.
- **Job** is the `SystemVssConnection` access token, with `scp: Actions.Results:{run}:{job} Actions.Runner:{run}:{job} Actions.UploadArtifacts:… Actions.GenericRead:…`.

"R01 row" refers to R01 §2.10. **Bold** marks a difference.

| R01 row | Method and path | Auth | When | Request | Response | Fixture |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | JIT config: base64 JSON of `.runner`, `.credentials`, `.credentials_rsaparams` | — | per runner | **can also come from env `ACTIONS_RUNNER_INPUT_JITCONFIG`** (`CommandSettings.cs:110-137`) | — | — |
| 3 | `POST {pipelines}/{id}/_apis/oauth2/token` | **none** (assertion in body) | start, and again on first use of each client | form `grant_type=client_credentials`, `client_assertion_type=…jwt-bearer`, `client_assertion` (RS256, `sub`=`iss`=client id, `aud`=URL, `nbf`, `exp`=+5 min, `jti`) | `{access_token, expires_in: 2999, token_type: "JWT"}` | `*/004-…oauth2-token.json` |
| 4 | `GET {pipelines}/{id}/_apis/connectionData?connectOptions=1&lastChangeId=-1&lastChangeId64=-1` | **none** | **3× at start, in the V2 flow too** | — | `{deploymentId, deploymentType, instanceId, locationServiceData}` | `shared/pipelines-apis-connection-data-*.json` |
| 5 | `POST broker/session` | Runner OAuth | start | `{sessionId: 0…0, ownerName, agent{id,name,version,osDescription,ephemeral,status,provisioningState}, useFipsEncryption: false, brokerSession: true}` | `201 {sessionId, ownerName, assignmentQueued, brokerSession}` | `*/005-broker-session-create.json` |
| 6 | `GET broker/message?sessionId&status=Online\|Busy&runnerVersion&os&architecture&disableUpdate` | Runner OAuth | loop; **also during the job** | — | `200 {messageId, messageType, body: "<JSON string>"}`, or **`202` with no body after ≈65 s** | `*/006`, `idle-runner/006` |
| 7 | `POST broker/acknowledge?sessionId&status&runnerVersion&os&architecture` | Runner OAuth | after a `RunnerJobRequest` with `should_acknowledge: true` | `{runnerRequestId}` | `200`, empty | `*/007` |
| 9 | `DELETE broker/session?sessionId` | Runner OAuth | exit | — | `204` | `*/…-broker-session-delete.json` |
| 10 | `POST {run_service_url}acquirejob` | **Runner OAuth** | per job | `{jobMessageId, runnerOS, billingOwnerId}` | `AgentJobRequestMessage` (section 5) | `*/009`, `*/job-message.json` |
| 11 | `POST {run_service_url}renewjob` | Job | at once, then every 60 s | `{planId, jobId}` | `{lockedUntil}` | `*/010`, `f09-timeout/020` |
| 12 | `POST {run_service_url}completejob` | Job | end (sent by the Worker) | `{planId, jobId, conclusion, outputs, stepResults[], annotations[], telemetry[], environmentUrl, billingOwnerId, infrastructureFailureCategory}` | `204` | `*/…-run-completejob.json` |
| 13 | `POST launch/actions/build/{plan}/jobs/{job}/runnerresolve/actions` | Job | setup, only when a step uses a remote action | `{actions:[{action, version}]}` | `{actions:{"name@ref":{repository_id, name, resolved_name, version, resolved_sha, tar_url, zip_url, authentication, package_details}}, errors:{}}` | `f01-checkout/012` |
| 14 | `GET codeload.github.com/{owner}/{repo}/tar.gz/{sha}` | **Basic** | setup | — | tarball | `f01-checkout/014-codeload-tarball.json` |
| 15 | `POST results/twirp/github.actions.results.api.v1.WorkflowStepUpdateService/WorkflowStepsUpdate` | Job | step changes | `{steps:[{external_id, number, name, status, started_at, completed_at, conclusion}], change_order, workflow_job_run_backend_id, workflow_run_backend_id}` | `{ok: true}` | `*/…-workflow-steps-update.json` |
| 16 | `WSS results/_ws/ingest.sock` | Job | from setup to the end | upgrade: `Authorization`, `User-Agent` only | text frames (section 6) | `*/…-results-ws-ingest-frames.jsonl` |
| 17 | `…/Receiver/Get{Step,Job}LogsSignedBlobURL`, then blob `PUT`, then `Create{Step,Job}LogsMetadata` | Job; blob: **SAS in URL, no header** | step end, job end | `{workflow_run_backend_id, workflow_job_run_backend_id, step_backend_id}`; metadata adds `uploaded_at`, `line_count` | `{logs_url}` (SAS); `{ok: true}` | `f01-checkout/015-022` |
| 18 | `…/GetStepSummarySignedBlobURL`, blob `PUT`, `CreateStepSummaryMetadata` | Job | step end, if a summary exists | as row 17 | as row 17 | `f03-summary/020-022` |
| 19 | `…/GetJobDiagLogsSignedBlobURL` | Job | **not observed** (only on debug runs, per source) | — | — | — |
| 26 | `GET github.com/{repo}/info/refs?service=git-upload-pack`, `POST …/git-upload-pack` | Basic (`x-access-token`, from `github.token`) | checkout step | git smart HTTP v2 (`Git-Protocol` header) | packfile | `f01-checkout/023-024` |
| **new** | `WSS broker/_ws/ping.sock`, from variable `system.runner.brokerwebsocketprobeurl` | **Job** | setup to finalise | upgrade only | no frames seen; closes at the end (1006) | `*/…-broker-ws-ping-frames.jsonl` |
| **new** | `GET` the URLs in `SystemVssConnection.data.ConnectivityChecks` (`broker/health`, `token/ready`, `run/health`), and `ConnectivityAndDNSChecks` (`{github,api,codeload,pkg,copilot-proxy}/_dns`) on some jobs | none | setup | — | 200/204 | `*/…-health.json`, `f04-outputs/012-018` |

Not observed, as expected: rows 2 (registration), 8, 20 and 21 (legacy, and `DeleteMessageAsync` is a no-op in the broker listener, `BrokerMessageListener.cs:428-431`), 22 and 23 (no refresh or update message was sent), and 24 and 25 (no OIDC, cache or artifacts were used).

## 3. R01 §3: verified vs unverified

1. **Broker paths and bodies: closed.**
   - The paths are `session` (singular, for both create and delete), `message` and `acknowledge` (`BrokerHttpClient.cs:60-264`). Bodies and query parameters are as in section 2.
   - `brokerSession: true` marks a broker-created session. `useFipsEncryption` is always sent (`false`) and is read only by the V1 decryptor (`MessageListener.cs:489`).
   - **The broker never encrypts:** bodies arrive as plain JSON strings, and `BrokerMessageListener.cs` holds no key or IV. AES exists only in V1 `MessageListener.DecryptMessage` (`MessageListener.cs:456-497`).
2. **`acquirejob`, `renewjob` and `completejob` fields: closed.**
   - The wire name is **`annotations`**; `jobAnnotations` is only the C# parameter (`RunServiceHttpClient.cs:130,145`). Annotations appear both per step (`stepResults[].annotations`) and at job level.
   - `conclusion` is a camelCase enum string, `succeeded`, `failed` or `canceled`, all observed in `index.json`. `succeededWithIssues`, `skipped` and `abandoned` exist in `TaskResult.cs`.
   - `stepResults` items use snake_case: `external_id`, `number`, `name`, `action_name`, `type`, `status`, `conclusion`, `started_at`, `completed_at`, `annotations`, `is_background`, `background_control_type`, `background_control_step_ids`.
   - Annotation `level` is `warning`, `failure` or `notice`, with `path`, `startLine`, `endLine`, `startColumn`, `endColumn` and `stepNumber` (`f05-annotations`).
   - `outputs` is `{name: {value}}`.
3. **Credentials and the token exchange: closed.**
   - `.credentials` = `{Scheme: "OAuth", Data: {ClientId, AuthorizationUrl}}`. `.runner` = `{AgentId, AgentName, DisableUpdate, Ephemeral, PoolId, PoolName, ServerUrl, WorkFolder, GitHubUrl, ServerUrlV2, UseV2Flow}`, all strings.
   - `.credentials_rsaparams` = `{d, dp, dq, exponent, inverseQ, modulus, p, q}`, base64 .NET `RSAParameters` with a 2048-bit modulus (`IRSAKeyManager.cs:81-106`).
   - The grant is `client_credentials` with a JWT-bearer client assertion.
   - **The algorithm is RS256**, or PS256 only when `requireFipsCryptography` is set (`VssSigningCredentials.cs:109-113,169-188`).
   - The assertion lives 5 min. The response is `{access_token (RS256 JWT, kid/x5t), expires_in: 2999, token_type: "JWT"}`.
4. **Does the broker listener need `connectionData`? Corrected.**
   - The broker loop itself doesn't, but a JIT runner on github.com still makes the calls. `CreateSessionAsync` connects the V1 `RunnerServer` whenever `ServerUrl` is set and differs from `ServerUrlV2` (`BrokerMessageListener.cs:126-132`).
   - That makes three VssConnections, hence three unauthenticated `connectionData` GETs (`RunnerServer.cs:73-77`).
   - A Hotstage `.runner` with no `ServerUrl` should skip them. That is untested.
   - Two token exchanges per runner were observed: one before the session, and one before `acquirejob`. Each client handler fetches its own token (`RawHttpMessageHandler.cs:124-160`); that reading wasn't traced to the end.
5. **`AgentJobRequestMessage`, `SystemVssConnection.data` and `ACTIONS_*`: closed.** See section 5.
6. **The launch service URL and the legacy route: closed.**
   - The URL comes from the job variable `system.github.launch_endpoint` (`https://launch.actions.githubusercontent.com`; `JobRunner.cs:72-83`). The route is `POST /actions/build/{planId}/jobs/{jobId}/runnerresolve/actions` (`LaunchHttpClient.cs:35,42`).
   - The legacy route is `TaskHttpClientBase.ResolveActionDownloadInfoAsync`: location id `27d7f831-88c1-4719-8ca1-6a061dad90eb`, api-version 6.0-preview.1. Its literal path comes from `connectionData`, not from source (`TaskHttpClientBase.cs:331-355`).
   - The legacy route is used only when the job's message type isn't `RunnerJobRequest`, which means V1 jobs (`ActionManager.cs:1065-1073`).
   - Local actions (`./…`) cause no launch call (`f10-actions`: one call, for checkout only).
7. **Results Twirp, the ingest frames and their owner: closed.** See section 6. The WebSocket belongs to `ResultServer` (`ResultsServer.cs:46-296`); its URL is `SystemVssConnection.data.FeedStreamUrl`.
8. **Cancellation, and `renewjob` 404: closed. Also a probable bug.**
   - Cancellation is a `JobCancellation` broker message, `{"jobId": "…", "timeout": "0.00:05:00.0000"}`, delivered on the `status=Busy` poll that the listener keeps open during the job.
   - It was **delivered four times, about 0.07 s apart**, and never acknowledged; broker `DeleteMessageAsync` is a no-op. The worker got `CancelRequest` over IPC.
   - The kill deadline is `max(timeout, 60 s) − 15 s` (`JobDispatcher.cs:1269-1286`).
   - The job ended `canceled`, with `if: always()` and `if: cancelled()` steps run (`f08-cancel/020-023`, `f09-timeout/021-024`).
   - A **`renewjob` 404** with a run-service error body stops renewal. The job is treated as abandoned and the worker is cancelled, with no forced kill (`JobDispatcher.cs:778-783,612-679`).
   - **Probable bug:** in the run-service overload of `RenewJobRequestAsync`, `request` is declared `null` and never assigned (`JobDispatcher.cs:750`). The non-404 error path after the first success dereferences it (`:810`). That would throw `NullReferenceException` and abandon the job on any transient renew error. Not observed; worth a test in P1-02.
9. **The v2.339.0 change list: closed, from the GitHub Releases page** (published 2026-12-10T10:41:57Z, 77 entries).
   - These are not dependency bumps:
     - "Stop fallback to old messagelistener on github.com" (#4785), which confirms R01;
     - "Add `X-Is-Retry` for retry requests" (#4884);
     - "Record broker websocket connection error messages" (#4826);
     - "Avoid error logging for successful WebSocket upgrades" (#4848);
     - "Fix GitHub context inheritance in embedded execution contexts" (#4799);
     - "remove bundled node20" (#4836);
     - the `update.finished` path fix (#4797);
     - libatomic for Node 25+ (#4640);
     - container hooks v0.9.0 (#4906);
     - Buildx v0.39.0 (#4863);
     - hashFiles on ESLint 10 (#4624).
   - The rest are dependency and toolchain bumps.
10. **IPC, the licence and the runner.server claim: two closed, one open.**
    - **IPC:** anonymous pipes. Each frame is an Int32 message type, then an Int32 byte length (host order), then a UTF-16LE body of at most 50,000,000 bytes (`ProcessChannel.cs:12-19,70-84`; `StreamString.cs:18,41-60`).
      - The types are `NewJobRequest=1` (the message JSON), `CancelRequest=2`, `RunnerShutdown=3` and `OperatingSystemShutdown=4`, the last three with empty bodies.
      - The worker never replies: its result is its exit code.
    - **Licence:** MIT, "Copyright (c) 2019 GitHub" (`LICENSE:1-2`).
    - **The runner.server port-dropping claim: still open.** It concerns runner.server, not the official runner, and nothing in this capture exercises it.
    - A related fact that may be what that claim is about: the launch client's leading-slash route drops any path in the launch endpoint (`LaunchHttpClient.cs:35`), and the raw clients resolve routes against their base URI.

## 4. R02 §3: verified vs unverified

- **Runner findings were read at `main`, not the tag: closed.**
  - Re-read at `v2.339.0` = `13844c3ec5197013b6e4d18e8931a5abaf4d6c37`.
  - Every cited file is identical at the tag and at `main` `75697f7df6b1104a47f8109b276e38f700fd921f` (`git diff --stat` empty). The R01 files are `Runner.cs`, `MessageListener.cs`, `BrokerMessageListener.cs`, `JobDispatcher.cs`, `ActionManager.cs`, `JobServerQueue.cs`, `ConfigurationStore.cs`, `Checks/ActionsCheck.cs`, `ExecutionContext.cs`, `AgentJobRequestMessage.cs`, `JobRunner.cs`, `UrlUtil.cs`, `docs/design/auth.md`, `docs/checks/actions.md` and `releaseNote.md`. The R02 files are `JobExtension.cs`, `ActionRunner.cs`, `PipelineTemplateEvaluator.cs`, `workflow-v1.0.json` and `ActionManifestManager.cs`.
  - So nothing R01 or R02 read at `main` differs at the tag. Line anchors are in this report.
- **The `Evaluate*` methods in `PipelineTemplateEvaluator.cs`: closed. There are 12**, with their schema definitions:

  | Line | Method | Schema |
  | --- | --- | --- |
  | 56 | `EvaluateStepContinueOnError` | `boolean-steps-context` |
  | 83 | `EvaluateStepDisplayName` | `string-steps-context` |
  | 110 | `EvaluateStepEnvironment` | `step-env` |
  | 138 | `EvaluateStepIf` | `step-if-result` |
  | 166 | `EvaluateStepInputs` | `step-with` |
  | 193 | `EvaluateStepTimeout` | `number-steps-context` |
  | 220 | `EvaluateJobContainer` | `container` |
  | 247 | `EvaluateJobOutput` | `job-outputs` |
  | 284 | `EvaluateEnvironmentUrl` | `string-runner-context-no-secrets` |
  | 311 | `EvaluateJobDefaultsRun` | `job-defaults-run` |
  | 348 | `EvaluateJobServiceContainers` | `services` |
  | 375 | `EvaluateJobSnapshotRequest` | `snapshot` |

  - The new stack (`WorkflowTemplateEvaluator.cs`) also has `EvaluateJobTimeout`, `EvaluateJobCancelTimeout`, `EvaluateJobContinueOnError`, `EvaluateConcurrency` and `EvaluateRunsOn`. The runner never calls them.
- **Does the server pre-evaluate `container` and `services`? Closed: no.**
  - `o01`'s `jobContainer` is `{"type":3, "expr":"matrix.image"}`, sent with the `matrix` context.
  - `o09`'s services arrive as a mapping token in which `credentials.username` is `expr: github.actor` and the password is an expression too.
  - The runner evaluates them in `InitializeJob` (`JobExtension.cs:250-275`).
- **Job `timeout-minutes`, `continue-on-error`, `runs-on` and concurrency in the message: closed. None of them is there.**
  - The only timeout and continue-on-error fields are the per-step `timeoutInMinutes` and `continueOnError` (`f09`, `o10`). The worker reads no job-level value (`JobExtensionRunner.cs:26`; no reference in `Runner.Worker`).
  - The server enforces the timeout by sending `JobCancellation` once the limit passes (`f09-timeout`: `JobCancellation` 63.8 s after the runner started, about 60 s into the job, then conclusion `canceled`).
  - It applies `continue-on-error` to the result: `o10-after` sees `needs.o10-continue-on-error.result == "success"`, although the job's own completejob said `failed`.
  - It resolves `runs-on`: `o04`'s expression from `needs` simply routed the job, and no `runs-on` reached the runner.
- **Where `secrets`, `vars`, `github.event` and `needs` sit: closed.**
  - `contextData` holds `github` (with `event`, `server_url`, `api_url`, `graphql_url`, `run_attempt`, `triggering_actor` and 24 more keys), `inputs`, `job`, `matrix`, `needs`, `strategy` and `vars`.
  - Secrets are **variables** with `isSecret: true` (`HOTSTAGE_TEST_SECRET`, `github_token`, `system.github.token`). The runner builds the `secrets` context from them (`ExecutionContext.cs:1011`; `Variables.cs:160-173`).
  - The test secret was sent to **only the 2 jobs that reference it** (`o06-secret-output`, and `o03-reusable-inner` through `secrets: inherit`).
  - **`needs` carries `result` and `outputs`:** `{"o06-secret-output": {result: "success", outputs: {plain: "not-a-secret"}}}`.
- **`@actions/workflow-parser` output and matrix expansion: open.** This is the parser side (P1-16), not observable from the runner. The observed side is that the server expands matrices, including `fromJSON` from `needs` (`o07-fromjson-matrix-alpha` and `-beta`, each with its own `matrix` context and `strategy.job-index`/`job-total`).
- **Step `env` before `if`, and the step `continue-on-error`/`timeout-minutes` methods: closed.**
  - `StepsRunner.RunAsync` evaluates `EvaluateStepEnvironment` (`StepsRunner.cs:114-139`) before `EvaluateStepIf` (`:219-221`). An `env` error marks the step failed and skips its `if`.
  - Observed in `o12`: the `if: false` step ended `failed` with "The template is not valid … (Line: 195, Col: 19)", the next step was skipped by `success()`, and the job failed. Composite actions behave the same (`CompositeActionHandler.cs:293` then `:400`).
  - The methods are `EvaluateStepContinueOnError`, from `ExecutionContext.ApplyContinueOnError` (`ExecutionContext.cs:1424-1455`), and `EvaluateStepTimeout`, from `StepsRunner.RunStepAsync` (`StepsRunner.cs:297-314`).
- **The licences of actions/runner and Gitea: closed.** Both are MIT, from their licence files: actions/runner `LICENSE` at the tag, and go-gitea/gitea `LICENSE` through the GitHub licence API, 14 Dec 2026. runner.server is MIT too.
- **npm publish dates for `@actions/workflow-parser`: closed.** From the npm registry: 0.3.61 on 2026-08-04T19:25:23Z, and 0.3.62 on 2026-11-23T16:01:05Z.
- **R02 §2.2, the server's internal order: still open.** It can't be seen from the runner side.
  - What the capture does show is the server's *outputs*:
    - job `if` evaluated, including `case()` (`o13`) and `needs` outputs (`o02`);
    - `runs-on` resolved;
    - matrices expanded;
    - reusable workflows flattened into a job `o03-reusable / inner`, with `system.workflowFileFullPath`, `workflowFileRef` and `workflowFileSha` variables (only on that job);
    - `parallel:` groups desugared (section 6).
  - `server_url`, `api_url` and `graphql_url` **are** sent by the server in `contextData.github`. The runner's fill-in at `JobExtension.cs:225-235` only runs when `server_url` is empty and the server isn't hosted.

## 5. The `AgentJobRequestMessage` at v2.339.0

**Fields** (`src/Sdk/DTPipelines/Pipelines/AgentJobRequestMessage.cs`; wire names are camelCase through `VssCamelCasePropertyNamesContractResolver`):

- **Always sent:**
  - `messageType` (`"RunnerJobRequest"`), `plan` {`planType`, `planId`, `version`, `artifactUri`, `artifactLocation`}, `timeline` {`id`, `changeId`, `location`};
  - `jobId`, `jobDisplayName`, `jobName`, `requestId`, `lockedUntil`;
  - `resources`, with `endpoints`. The class also allows `repositories` and `containers`, but neither was sent.
- **Optional** (`EmitDefaultValue = false`):
  - `jobContainer`, `jobServiceContainers`, `jobOutputs` (template tokens);
  - `contextData`, `workspace`, `actionsEnvironment` {`name`, `url` token}, `snapshot`, `billingOwnerId`;
  - `enableDebugger`, `debuggerTunnel`, `debuggerWelcomeMessage`.
- **Through private fields:** `environmentVariables` (list of tokens: workflow `env`, then job `env`), `defaults`, `fileTable`, `mask` [{`type`, `value`}], `steps`, `variables` {name: {`value`, `isSecret`}}, `dependencies`, and the legacy `jobSidecarContainers`.

**Observed across 35 messages:**

- These were always present: `billingOwnerId`, `contextData`, `defaults`, `environmentVariables`, `fileTable`, `jobDisplayName`, `jobId`, `jobName`, `lockedUntil`, `mask`, `messageType`, `plan`, `requestId`, `resources`, `steps`, `timeline`, `variables`.
- `snapshot` was null in all 35.
- `jobContainer` and `jobServiceContainers` were set in 2 each, `jobOutputs` in 4, and `actionsEnvironment` in 1.
- `workspace`, the debugger fields and `dependencies` were never sent.

**Steps:**

- `type` is the string `"action"` or `"BackgroundStepControl"`.
- An action step has `id`, `name` (`__run`, `__actions_checkout`, `__self`), `contextName`, `condition` (an expression string such as `success() && (case(runner.os == 'Linux', true, false))`), `continueOnError`, `timeoutInMinutes`, `reference` {`type`: `script` or `repository`}, `displayNameToken`, `environment`, `inputs`, `background` and `parallelGroupId`.
- A control step has `controlType` (`wait`, `wait-all` or `cancel`) and `stepIds`.

**`variables`:** 59 distinct names. They fall into four groups:

- feature flags: `actions_*`, `DistributedTask.*`, `RunService.*`;
- `system.github.{job, token, token.permissions, launch_endpoint, results_endpoint, results_upload_with_sdk}`;
- `system.orchestrationId`, `system.runner.brokerwebsocketprobeurl` and `system.runner.lowdiskspacethreshold`;
- the referenced secrets.

**`SystemVssConnection`:** `url` is `{run_service_url}`, `authorization` is `{scheme: "OAuth", parameters: {AccessToken}}` (the job token), and `data` holds these keys:

| Key | Use (file:line at the tag) |
| --- | --- |
| `CacheServerUrl` | `ACTIONS_CACHE_URL` (`NodeScriptActionHandler.cs:58`) |
| `PipelinesServiceUrl` | overrides `ACTIONS_RUNTIME_URL` (`:62`) |
| `ResultsServiceUrl` | `ACTIONS_RESULTS_URL` (`:71`) |
| `GenerateIdTokenUrl` | `ACTIONS_ID_TOKEN_REQUEST_URL`/`_TOKEN` (`:66`; `ScriptHandler.cs:315`). Empty here, because no `id-token` permission was granted |
| `FeedStreamUrl` | the ingest WebSocket (`JobServerQueue.cs:130-136`) |
| `ConnectivityChecks`, `ConnectivityAndDNSChecks` | JSON lists of URLs to probe (`JobExtension.cs:612-639`) |
| `ServerId`, `ServerName` | sent empty; never read |

**`ACTIONS_*` given to steps:**

| Variable | Derived from | Set for |
| --- | --- | --- |
| `ACTIONS_RUNTIME_URL` | `SystemVssConnection.url`, or `data.PipelinesServiceUrl` if set | Node and container actions, not `run:` |
| `ACTIONS_RUNTIME_TOKEN` | the job token | Node and container actions, not `run:` |
| `ACTIONS_CACHE_URL` | `data.CacheServerUrl` | Node and container actions |
| `ACTIONS_RESULTS_URL` | `data.ResultsServiceUrl` | Node and container actions |
| `ACTIONS_ID_TOKEN_REQUEST_URL` | `data.GenerateIdTokenUrl` | all steps, when it is set |
| `ACTIONS_ID_TOKEN_REQUEST_TOKEN` | the job token | all steps, when `GenerateIdTokenUrl` is set |
| `ACTIONS_CACHE_SERVICE_V2` | `"True"` when the variable `actions_uses_cache_service_v2` is true | Node actions only |
| `ACTIONS_CACHE_MODE` | the variable `actions_cache_mode` | Node and container actions |
| `ACTIONS_ORCHESTRATION_ID` | the variable `system.orchestrationId`, when `actions_set_orchestration_id_env_for_actions` is true | all steps |

The setters are `NodeScriptActionHandler.cs:54-92`, `ContainerActionHandler.cs:220-253` and `ScriptHandler.cs:314-327`.

## 6. Results, live logs, cancellation, `X-Is-Retry` and acknowledge

- **Twirp methods** (all `POST`, with a bearer job token; `ResultsHttpClient.cs:615-624`):
  - `results.services.receiver.Receiver/` with `GetStepSummarySignedBlobURL`, `CreateStepSummaryMetadata`, `GetStepLogsSignedBlobURL`, `CreateStepLogsMetadata`, `GetJobLogsSignedBlobURL`, `CreateJobLogsMetadata` and `GetJobDiagLogsSignedBlobURL`;
  - `github.actions.results.api.v1.WorkflowStepUpdateService/WorkflowStepsUpdate`.
  - All were observed except `GetJobDiagLogsSignedBlobURL`.
  - `WorkflowStepsUpdate` carries a growing `change_order`, uses integer `status` and `conclusion`, and starts with step 1 "Set up job".
- **Blob uploads:** `PUT` to `productionresultssa{N}.blob.core.windows.net/actions-results/{run}/workflow-job-run-{job}/logs/steps/step-logs-{step}.txt?…`. The SAS is a user-delegation SAS whose query parameter names are `se, sig, ske, skoid, sks, skt, sktid, skv, sp, spr, sr, st, sv`. The headers are `x-ms-blob-type: BlockBlob`, `x-ms-version` and `If-None-Match: *`, and the body is plain text log lines with timestamps.
- **The ingest WebSocket frame:**
  - one text message per batch, `{"value": [lines…], "stepId": "<step GUID>", "startLine": n, "count": n}`;
  - client to server only, nothing read back;
  - lines are batched per step, with up to 100 lines per message, every 250 ms (500 ms after the first minute) (`JobServerQueue.cs:32-36,336-447`; `ResultsServer.cs:237-256`).
  - The sanitised frames are in `*-results-ws-ingest-frames.jsonl`. The source writes indented JSON in 1024-byte fragments, which mitmproxy reassembles. The fixtures store each frame as parsed JSON, so the original whitespace isn't kept.
- **How cancellation and timeouts arrive:**
  - Both are a broker `JobCancellation` message on the open `GET /message?status=Busy` poll.
  - The REST cancel arrived about 25 s after the job started; the timeout arrived when `timeout-minutes` expired.
  - The listener then sends `CancelRequest` to the worker. The worker runs `always()` and `cancelled()` steps, uploads logs, and sends `completejob` with `conclusion: "canceled"`. The listener deletes the session.
  - Renewals continue every 60 s until then.
- **`X-Is-Retry: 1`** (new in v2.339.0, #4884):
  - It is added by `VssHttpRetryMessageHandler` on the second and later attempts of a request it retries: 429, 502, 503, 504 and network errors, plus 500 for the token client (`VssHttpRetryMessageHandler.cs:98-107`).
  - Application-level retries build a new request without it.
  - **It was never observed**, because no request was retried during the capture. A Hotstage server may treat it as a hint for idempotency, not a different operation.
- **Acknowledge:**
  - It tells the broker that the runner received a `RunnerJobRequest`, before `acquirejob`. It is sent only when the message body says `should_acknowledge: true`, which the source comments as a "Temporary feature flag" (`Runner.cs:711`).
  - It is best effort: one try, a 5 s timeout, the response ignored. The only exception is the `AcknowledgeJobNotFound` broker error, after which an ephemeral runner exits without acquiring the job (`Runner.cs:717-727`).
  - `X-Actions-Session` is a different thing: a random GUID per process (listener and worker differ), sent on every raw-client request (`RawClientHttpRequestSettings.cs:100-103,166-169`).

**Other observations:**

- **Parallel steps are desugared by the server.** `parallel:` becomes background action steps `__parallel_0_N` with a shared `parallelGroupId`, plus a `BackgroundStepControl` `wait` over them (`o11-background`). Step numbers in `stepResults` follow completion order, so a background step finishes as step 2 after step 3.
- **Sparse step numbering.** In `f10-actions`, the step results are numbered 1, 2, 3, 4, 6, 7, 8 and 9. Number 5 is the main step of the JavaScript action nested in the composite action, which gets no result of its own. Its post step appears as 6, under the composite step's name ("Post Local composite action…"). 7 and 8 are the post steps of the direct JavaScript action and of checkout.
- **A secret job output is dropped by the runner.** In `o06`, `completejob.outputs` holds only `plain`, and the run log warns "Skip output 'leaked' since it may contain secret" (`JobExtension.cs:821-825`).
- **The environment URL is evaluated by the runner** and returned as `completejob.environmentUrl` (`o08`). It worked in this private repository on the Free plan.
- **A re-run** sends a new message with `github.run_attempt = 2` and the same `triggering_actor`. Only the failed job ran again (`o14-flaky-attempt-2`).

## 7. Cases: ran or skipped

All 24 cases ran in 7 workflow runs (6 dispatches and 1 re-run of failed jobs). None was skipped.

| Case | Fixture folder(s) | Result |
| --- | --- | --- |
| F01 checkout | `f01-checkout` | succeeded; git smart HTTP through the proxy |
| F02 run | `f02-run` | succeeded |
| F03 step summary | `f03-summary` | succeeded; summary upload observed |
| F04 step and job output | `f04-outputs`, `f04-consumer` | succeeded |
| F05 annotations | `f05-annotations` | succeeded; warning, error and notice with file and line |
| F06 matrix | `f06-matrix-1-plain`, `f06-matrix-2-plain` | succeeded |
| F07 service container | `f07-service` | succeeded (redis) |
| F08 cancellation through REST | `f08-cancel` | canceled |
| F09 timeout | `f09-timeout` | canceled at 1 min |
| F10 JavaScript and composite actions, post steps | `f10-actions` | succeeded; sparse numbering |
| O01 matrix job, container from the matrix | `o01-matrix-container-*` | succeeded |
| O02 job `if` on `needs` outputs | `producer`, `o02-needs-if` | succeeded |
| O03 reusable workflow, `secrets: inherit`, outputs | `o03-reusable-inner`, `o03-after` | succeeded |
| O04 `runs-on` from an expression | `o04-runs-on-expression` | succeeded |
| O05 `env` at three levels | `o05-env-levels` | succeeded |
| O06 job output from a secret | `o06-secret-output`, `o06-after` | succeeded; output dropped with a warning |
| O07 `fromJSON` matrix from `needs` | `o07-fromjson-matrix-*` | succeeded |
| O08 `environment` with a URL from `steps` | `o08-environment` | succeeded |
| O09 service with credentials | `o09-service-credentials` | succeeded, see below |
| O10 job `timeout-minutes` and `continue-on-error` | `o10-continue-on-error`, `o10-after` | failed, shown as success in `needs` |
| O11 background and parallel steps | `o11-background` | succeeded |
| O12 step `env` error with `if: false` | `o12-env-error-if-false` | failed (section 4) |
| O13 `case()` at job and step level | `o13-case` | succeeded |
| O14 re-run of a failed job | `o14-flaky`, `o14-flaky-attempt-2`, `o14-stable` | failed, then succeeded |

**O09's credentials differ from the brief.** Docker Hub rejects dummy credentials, so the case uses the pattern GitHub's docs show: `ghcr.io/valkey-io/valkey:8-alpine` (public) with `username: github.actor` and `password: secrets.GITHUB_TOKEN`. That token is short-lived and expires with the job.

`smoke` is an extra job that checked the setup.

Self-hosted jobs use no GitHub-hosted minutes. actionlint 1.7.12 rejects the `background`, `wait`, `cancel` and `parallel` step keys, which GitHub accepted. The case workflows are not linted by CI.

## 8. Limits of this capture

- **One runner version, one day, one region.** The run service was `run-actions-{1,2,3}-azure-eastus` and the pipelines service was `pipelinesghubeus8`. GitHub may change any server-side behaviour without a runner release.
- **Docker image pulls bypassed the proxy.** The guest's Docker daemon had no proxy settings, so registry traffic, including o09's ghcr login, isn't in the fixtures.
- **No retry, refresh, update, OIDC, cache or artifact traffic happened**, so rows 19 and 22 to 25, and `X-Is-Retry`, are known from source only.
- **The idle runners' session delete wasn't captured.** Their registrations were deleted and the VM was stopped while they polled.

## 9. Raw captures and the spike CA

- **The spike CA has been deleted.** It was trusted only inside the guest, which no longer exists, and never on the host. A rerun creates a new one.
- **The raw captures stay in `~/hotstage-spike/protocol/raw/` (mode 0700) on the capture machine until the owner decides.** They are the only way to:
  - rerun or fix the sanitiser and regenerate `fixtures/` byte for byte;
  - repeat the known-value check;
  - read a body that the fixtures omit or summarise.
- **None of their credentials still works:**
  - Every runner registration has been deleted, so the JIT configs and RSA keys are dead.
  - The OAuth and job tokens and the SAS URLs expire by 16:32 UTC on 14 Dec 2026, the latest expiry in the capture.
  - The test secret is a dummy value, and it has been deleted from the throwaway repository.
- If the owner decides against keeping them, run `rm -r ~/hotstage-spike/protocol/raw`.
