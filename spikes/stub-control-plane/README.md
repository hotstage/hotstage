# Stub control plane spike (P1-02)

Can GitHub's own runner, unmodified, run real jobs against a control plane
that Hotstage writes, with no contact with GitHub during the run? Yes. The
findings are in [report.md](report.md). This file says how to run the spike
again.

## What is here

| Path | What it is |
| --- | --- |
| `stub/` | The stub control plane: one Go binary, `hsstub`, standard library only |
| `host/prepare.sh` | Fetches the `actions/checkout` tarball, makes the test repository, builds `hsstub`, makes the spike CA |
| `host/driver.py` | Builds the guest template, runs jobs on clones, writes `results/` |
| `guest/hs-stub-setup` | Run once in the template: trusts the CA, maps the host name, starts the loopback forwarder |
| `guest/hs-stub-runner` | Starts the runner on a clone with a JIT config |
| `results/` | Raw output of every run in the report, written by `driver.py` |

`hsstub` has three subcommands:

- `hsstub ca -dir DIR` makes the throwaway, name-constrained CA.
- `hsstub serve -dir DIR -fixtures F -repos R -actions A` serves the guest
  (HTTPS on `DIR/guest.sock`) and the driver (plain HTTP on
  `DIR/control.sock`). It never listens on a TCP port.
- `hsstub pipe SOCKET` copies standard input and output to a Unix socket.
  QEMU's `guestfwd` runs it for every connection the guest makes to
  `10.0.2.100:443`.

## Versions

| Part | Version | Source |
| --- | --- | --- |
| Go | 1.27.5, linux-amd64 | `go.dev/dl`, SHA-256 `174b28eaedab04ef98bf14ee72d24122d14f66fcde618c76028b61d9f88fff91`, checked against the `go.dev/dl/?mode=json` listing |
| Runner | 2.339.0, linux-x64, unmodified | GitHub release, SHA-256 `f0838d46be1acab720e7d01fdb60ff7b3b5b6c763c3de9d045aadfcbbb4a1599` |
| Guest image | Ubuntu 26.04.1 LTS cloud image, build 20261129, kernel 7.0.0-44-generic | Ubuntu cloud images; `SHA256SUMS.gpg` signature and image checksum checked |
| Guest tools | git 2.53.0, curl 8.18.0, OpenSSL 3.5.5 | Ubuntu packages in the image |
| QEMU | 11.1.4 | Arch package on the host |
| `actions/checkout` | commit `3d3c42e5aac5ba805825da76410c181273ba90b1` (the one P1-01 captured), tarball SHA-256 `b59292069298c7be5ffd9c636431a229faff70ece00e0c24fd31baeb7b309fa3` | `codeload.github.com`, fetched once before any run; the digest matches the P1-01 capture |

The guest has 4 vCPUs and 4 GiB of memory (P1-14 used 16 GiB; a hello-world
job does not need it).

## Running it again

You need the P1-14 tooling (`spikes/fast-vms/host`) and its base image, built
with `spikes/fast-vms/host/build-base.sh`, and the P1-14 venv. The commands
below use the P1-14 default paths under `~/hotstage-spike`. `prepare.sh`
builds with the Go at `~/hotstage-spike/stub/toolchain/go` (or `$HS_GO`):
unpack the Go 1.27.5 tarball there after checking its SHA-256 against the
`go.dev/dl/?mode=json` listing.

```bash
cd spikes/stub-control-plane
host/prepare.sh                     # tarball, test repository, hsstub, CA
PY=~/hotstage-spike/venv/bin/python
$PY -B host/driver.py template      # about 40 s: boot, set up, park
$PY -B host/driver.py run hello --probe
$PY -B host/driver.py run checkout --probe
$PY -B host/driver.py run hello --runs 10 --label timing-hello
$PY -B host/driver.py batch "fail" "outputs" \
  "sleep --label cancel --cancel-after 5" \
  "sleep --label timeout --timeout-min 1 --wait 240" \
  "sleep --label renew-bug --fail-renew 2 --fail-renew-count 5 --wait 450"
$PY -B host/driver.py cleanup       # removes the clones and the template
```

`run` runs its jobs one after another, so the timed runs never overlap.
`batch` runs several single jobs at once on one stub, for the tests that
mostly wait; it is never used for timings. Each run writes
`results/LABEL.json`. Other options: `--server-url same|empty`,
`--drop PATH` (remove a field from the job message), `--no-fwd` (stop the
guest's loopback forwarder first) and `--poll-hold`.

No step needs sudo. The stub, QEMU and the clones all run as the user. The
CA's private key lives in `~/hotstage-spike/stub/state/` and the CA is
trusted only inside the guest. Delete that directory when you are done.

## Runs

The stub queued 77 jobs in all, each on a fresh clone of one template. 71
are in `results/`:

| Files | Jobs | What |
| --- | --- | --- |
| `try-checkout`, `try-nofwd` | 2 | First checkout run; the loopback trap with the forwarder stopped |
| `hello-offline`, `checkout-offline` | 2 | Steps 1 to 3, with network probes |
| `fail`, `outputs`, `cancel`, `timeout` | 4 | Steps 4 to 7 |
| `renew-once`, `renew-bug` | 2 | Step 9 |
| `serverurl-*` | 3 | `ServerUrl` differs, equal, omitted |
| `timing-hello`, `timing-hello-no-serverurl` | 20 | Step 8 |
| `ablation/*`, `env-check` | 38 | Minimum job message |

The other 6: one hello-world trial run replaced by `hello-offline`; two
`ServerUrl` runs repeated one at a time, because in a batch their
`connectionData` calls could not be told apart; two field-drop runs repeated
after the hello step's environment line was fixed to print `unset` instead
of failing; and one job queued in a smoke test of the stub on the host, with
no runner.

Runs before `env-check` printed the hello step's environment line with
`printenv`, which gives the same output when all four variables are set.
