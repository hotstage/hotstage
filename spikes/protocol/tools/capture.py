"""Host driver for the protocol capture spike (unit P1-01).

  capture.py serve [--slots 6] [--minutes 120]
      Boot the P1-14 guest (cold boot, reflink copy of base.raw), trust the
      spike CA inside the guest only, and keep every runner slot filled with
      a fresh just-in-time (JIT) runner behind its own proxy port. Stops
      when $HS_PROTO/stop exists or the time is up, then deletes every
      runner registration it created and the VM.
  capture.py cleanup
      Delete any registration this driver created that still exists, and
      list the repository's runners (expect 0).

Reuses spikes/fast-vms/host/hsvm.py for QEMU and the guest agent. Run with
a venv's interpreter (standard library only), with tools/proxy.sh running.

Secrets: the GitHub token comes from `gh auth token` and stays in memory.
JIT configs go from the API reply to the guest over the virtio console and
to $HS_PROTO/raw/secrets (mode 0600, for the sanitiser's known-value
check), nowhere else. Errors name the method, path and status only, never
a body or a header.
"""

import argparse
import json
import os
import secrets as pysecrets
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROTO = Path(os.environ.get("HS_PROTO", Path.home() / "hotstage-spike" / "protocol"))
RAW = PROTO / "raw"
SECRETS = RAW / "secrets"
VMROOT = PROTO / "vm"
REPO = os.environ.get("HS_CAPTURE_REPO", "hotstage/protocol-capture-spike")
LABELS = ["self-hosted", "Linux", "X64", "hotstage-capture"]
BASE_PORT = 18080
CA_GUEST = "/usr/local/share/ca-certificates/hotstage-spike-protocol.crt"

os.environ.setdefault("HS_MEM_GIB", "12")
os.environ.setdefault("HS_CPUS", "8")
sys.path.insert(0, str(HERE.parent.parent / "fast-vms" / "host"))
import hsvm  # noqa: E402

if REPO.split("/")[0] == "hotstage-reference":
    sys.exit("never use the hotstage-reference organisation for this unit")


class ApiError(RuntimeError):
    pass


class GitHub:
    """The REST calls the driver needs (docs.github.com, API 2026-03-10,
    checked 2026-12-14): generate-jitconfig, delete and list runners."""

    def __init__(self):
        out = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=False)
        if out.returncode != 0 or not out.stdout.strip():
            raise SystemExit("gh auth token failed; log in with gh first")
        self._token = out.stdout.strip()

    def call(self, method, path, body=None, ok=(200, 201, 204)):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request("https://api.github.com" + path, data=data, method=method)
        req.add_header("Accept", "application/vnd.github+json")
        req.add_header("X-GitHub-Api-Version", "2026-03-10")
        req.add_header("User-Agent", "hotstage-protocol-spike")
        req.add_header("Authorization", "Bearer " + self._token)
        for attempt in range(5):
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    text = r.read().decode()
                    if r.status not in ok:
                        raise ApiError(f"{method} {path}: HTTP {r.status}")
                    return json.loads(text) if text else None
            except urllib.error.HTTPError as e:
                code = e.code
                e.close()
                if code in (429, 500, 502, 503, 504) and attempt < 4:
                    time.sleep(2**attempt)
                    continue
                raise ApiError(f"{method} {path}: HTTP {code}") from None
            except urllib.error.URLError as e:
                if attempt < 4:
                    time.sleep(2**attempt)
                    continue
                raise ApiError(f"{method} {path}: {e.reason}") from None
        raise ApiError(f"{method} {path}: gave up")

    def jit(self, name):
        r = self.call(
            "POST",
            f"/repos/{REPO}/actions/runners/generate-jitconfig",
            {"name": name, "runner_group_id": 1, "labels": LABELS, "work_folder": "_work"},
        )
        return r["runner"]["id"], r["encoded_jit_config"]

    def delete_runner(self, rid):
        try:
            self.call("DELETE", f"/repos/{REPO}/actions/runners/{rid}")
            return "deleted"
        except ApiError as e:
            if "HTTP 404" in str(e):
                return "already gone"
            raise

    def runners(self):
        return self.call("GET", f"/repos/{REPO}/actions/runners?per_page=100")["runners"]


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def record(rec):
    rec["t"] = time.time()
    with open(RAW / "runners.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")


def private_file(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(data)


class CaptureVm(hsvm.Vm):
    """hsvm.Vm with a hard time limit on the QEMU process."""

    minutes = 150

    def _spawn(self, cmd):
        super()._spawn(["timeout", "--kill-after=30s", f"{self.minutes}m", *cmd])


def boot(minutes):
    base = hsvm.IMAGES / "base.raw"
    if not base.exists():
        raise SystemExit(f"{base} is missing; run spikes/fast-vms/host/build-base.sh")
    vmdir = VMROOT / "capture"
    if vmdir.exists():
        raise SystemExit(f"{vmdir} exists: a VM from an earlier run? Run cleanup first")
    VMROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    disk = VMROOT / "disk.raw"
    seed = VMROOT / "seed.img"
    for f in (disk, seed):
        if f.exists():
            raise SystemExit(f"{f} exists; run cleanup first")
    hsvm.reflink(base, disk)
    hsvm.make_seed(seed, "hs-protocol-capture", "hs-capture")
    CaptureVm.minutes = minutes + 10
    vm = CaptureVm("qemu", "capture", root=VMROOT)
    vm.boot(disk, seed)
    vm.agent.ping(timeout=120)
    log(f"guest up, VM pid {vm.proc.pid}")
    return vm


def setup_guest(vm):
    a = vm.agent
    a.check("/usr/lib/systemd/systemd-networkd-wait-online -q --timeout=90", timeout=120)
    ca = (PROTO / "ca" / "mitmproxy-ca-cert.pem").read_text()
    a.put(CA_GUEST, ca, mode="0644")
    a.check("update-ca-certificates >/dev/null", timeout=120)
    a.put("/usr/local/sbin/hs-slot", (HERE / "guest" / "hs-slot").read_text(), mode="0755")
    code = a.check(
        f"curl -sS -o /dev/null -w '%{{http_code}}' --proxy http://10.0.2.2:{BASE_PORT + 1} https://api.github.com/zen",
        timeout=60,
    ).strip()
    if code != "200":
        raise RuntimeError(f"guest could not reach api.github.com through the proxy: {code}")
    versions = a.check(
        "cat /home/runner/actions-runner/bin/Runner.Listener.deps.json >/dev/null && "
        "grep -h '^VERSION=\\|^PRETTY' /etc/os-release; uname -r; docker --version; git --version",
        timeout=60,
    )
    (RAW / "guest-versions.txt").write_text(versions)
    log("guest trusts the spike CA and reaches GitHub through the proxy")


def start_slot(vm, gh, slot, counter):
    name = f"hs-cap-{slot}-{counter}-{pysecrets.token_hex(2)}"
    rid, jit = gh.jit(name)
    private_file(SECRETS / f"jit-{rid}.txt", jit)
    port = BASE_PORT + slot
    path = f"/run/hs-jit-{slot}"
    vm.agent.put(path, jit, mode="0600")
    del jit
    vm.agent.check(f"hs-slot {slot} {port} {path}", timeout=120)
    record({"event": "start", "slot": slot, "port": port, "runner_id": rid, "name": name})
    log(f"slot {slot}: runner {name} (id {rid}) started on port {port}")
    return {"runner_id": rid, "name": name}


def save_diag(vm, slot, inst):
    """Copy the runner's _diag folder and console log to raw/diag."""
    d = RAW / "diag"
    d.mkdir(mode=0o700, exist_ok=True)
    rc, out = vm.agent.call(
        f"tar -C /home/runner/slots/{slot} -czf - _diag -C /run/hs slot-{slot}.log | base64 -w0", timeout=120
    )
    if rc == 0:
        private_file(d / f"{inst['name']}.tgz.b64", out)


def serve(args):
    gh = GitHub()
    for d in (RAW, SECRETS):
        d.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(d, 0o700)
    stop_file = PROTO / "stop"
    stop_file.unlink(missing_ok=True)
    deadline = time.monotonic() + args.minutes * 60
    vm = boot(args.minutes)
    slots = {k: None for k in range(1, args.slots + 1)}
    created = []
    counter = 0
    seen = 0
    try:
        setup_guest(vm)
        while not stop_file.exists() and time.monotonic() < deadline:
            for k in slots:
                if slots[k] is None:
                    counter += 1
                    slots[k] = start_slot(vm, gh, k, counter)
                    created.append(slots[k]["runner_id"])
            with vm.agent.cv:
                vm.agent.cv.wait(2)
                new = vm.agent.events[seen:]
                seen = len(vm.agent.events)
            if vm.agent.closed:
                raise RuntimeError("guest agent connection closed")
            for e in new:
                if e["name"] != "slot-exit":
                    continue
                slot, rc = (int(x) for x in e["detail"].split()[:2])
                inst = slots.get(slot)
                if not inst:
                    continue
                record({"event": "exit", "slot": slot, "runner_id": inst["runner_id"], "name": inst["name"], "rc": rc})
                log(f"slot {slot}: runner {inst['name']} exited ({rc})")
                save_diag(vm, slot, inst)
                slots[slot] = None
        log("stopping: " + ("stop file" if stop_file.exists() else "time limit"))
    finally:
        for rid in created:
            try:
                log(f"runner {rid}: {gh.delete_runner(rid)}")
            except ApiError as e:
                log(f"runner {rid}: delete failed: {e}")
        vm.stop()
        vm.remove(keep_logs=True)
        for f in (VMROOT / "disk.raw", VMROOT / "seed.img"):
            f.unlink(missing_ok=True)
        log(f"VM stopped and its disks removed; runners created: {len(created)}")


def cleanup(_args):
    gh = GitHub()
    ids = set()
    if (RAW / "runners.jsonl").exists():
        for line in (RAW / "runners.jsonl").read_text().splitlines():
            ids.add(json.loads(line)["runner_id"])
    for rid in sorted(ids):
        log(f"runner {rid}: {gh.delete_runner(rid)}")
    left = gh.runners()
    log(f"runners left in {REPO}: {len(left)}")
    for f in (VMROOT / "disk.raw", VMROOT / "seed.img"):
        if f.exists():
            f.unlink()
            log(f"removed {f}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve")
    s.add_argument("--slots", type=int, default=6)
    s.add_argument("--minutes", type=int, default=120)
    sub.add_parser("cleanup")
    args = p.parse_args()
    {"serve": serve, "cleanup": cleanup}[args.cmd](args)


if __name__ == "__main__":
    main()
