"""Drive the P1-02 stub control plane against P1-14 QEMU clones.

  driver.py template                       build the variant-A template
  driver.py run CASE [options]             run CASE on fresh clones
  driver.py cleanup                        delete the template and clones

Standard library only; run it with a venv's interpreter (README.md). The
stub runs as this script's child for the length of one command. The guest's
network is QEMU user mode with restrict=on: it reaches nothing but the
stub, through guestfwd 10.0.2.100:443 -> "hsstub pipe" -> the stub's Unix
socket. No JIT config, token or signed URL is printed or saved.
"""

import argparse
import base64
import json
import os
import secrets
import shutil
import signal
import statistics
import subprocess
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

os.environ.setdefault("HS_MEM_GIB", "4")  # before hsvm reads it
HERE = Path(__file__).resolve().parent
SPIKE_ROOT = HERE.parent
sys.path.insert(0, str(SPIKE_ROOT.parent / "fast-vms" / "host"))
import hsvm  # noqa: E402  (P1-14's VM helpers, reused unchanged)
from hsvm import IMAGES, RUNS, UnixHTTP, Vm, make_seed, now, reflink  # noqa: E402

STUB = Path(os.environ.get("HS_STUB_DIR", Path.home() / "hotstage-spike" / "stub"))
STATE = STUB / "state"
TPL = RUNS / "templates" / "stub-qemu-A"
RESULTS = SPIKE_ROOT / "results"
CHECKOUT_SHA = "3d3c42e5aac5ba805825da76410c181273ba90b1"
GUEST_FILES = ["hs-stub-setup", "hs-stub-runner"]


class StubVm(Vm):
    """A P1-14 QEMU VM whose only network path leads to the stub."""

    def qemu_cmd(self, *a, **kw):
        cmd = super().qemu_cmd(*a, **kw)
        i = cmd.index("user,id=n0")
        cmd[i] = (
            "user,id=n0,restrict=on,"
            f"guestfwd=tcp:10.0.2.100:443-cmd:{STUB / 'hsstub'} pipe {STATE / 'guest.sock'}"
        )
        return cmd


# --- the stub ---------------------------------------------------------------


class Stub:
    def __init__(self, poll_hold="50s"):
        self.proc = subprocess.Popen(
            [
                str(STUB / "hsstub"), "serve", "-dir", str(STATE),
                "-fixtures", str(SPIKE_ROOT.parent / "protocol" / "fixtures"),
                "-repos", str(STUB / "repos"), "-actions", str(STUB / "actions"),
                "-checkout-sha", CHECKOUT_SHA, "-poll-hold", poll_hold,
            ],
            stdin=subprocess.DEVNULL,
            stdout=open(STUB / "stub.log", "a"),
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        hsvm.wait_for_path(STATE / "control.sock", 10)

    def call(self, method, path, body=None, timeout=None):
        conn = UnixHTTP(STATE / "control.sock")
        if timeout:
            conn.timeout = timeout
        data = json.dumps(body).encode() if body is not None else None
        conn.request(method, path, body=data, headers={"Content-Type": "application/json"} if data else {})
        resp = conn.getresponse()
        text = resp.read().decode()
        conn.close()
        if resp.status >= 300:
            raise RuntimeError(f"stub {method} {path}: {resp.status} {text[:200]}")
        return json.loads(text) if text else None

    def stop(self):
        if self.proc.poll() is None:
            os.killpg(self.proc.pid, signal.SIGTERM)
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(self.proc.pid, signal.SIGKILL)
                self.proc.wait(timeout=10)


# --- template -----------------------------------------------------------------


def cmd_template(a):
    if TPL.exists():
        sys.exit(f"{TPL} exists; run 'driver.py cleanup' first")
    TPL.mkdir(parents=True)
    stub = Stub()  # guestfwd needs the socket to exist only when used, but keep parity
    vm = StubVm("qemu", "tpl-stub-A", root=TPL)
    disk, seed, mem = TPL / "disk.raw", TPL / "seed.img", TPL / "mem"
    reflink(IMAGES / "base.raw", disk)
    make_seed(seed, "hs-tpl-stub-A", "hs-template")
    meta = {"backend": "qemu", "variant": "A", "disk": str(disk), "seed": str(seed),
            "snapshot": str(TPL / "snapshot"), "mem": str(mem), "mem_gib": hsvm.MEM_GIB}
    try:
        vm.boot(disk, seed, mem_backend=mem)
        if vm.agent.wait_event("hello", 120) is None:
            raise RuntimeError("the guest agent never said hello")
        vm.agent.check(
            "cloud-init status --wait >/dev/null; systemctl is-system-running --wait >/dev/null;"
            " until systemctl is-active -q docker; do sleep 0.1; done", 300)
        meta["booted_s"] = round(now() - vm.t["create"], 3)
        vm.agent.put("/usr/local/share/ca-certificates/hotstage-spike.crt", (STATE / "ca.pem").read_bytes(), "0644")
        for f in GUEST_FILES:
            vm.agent.put(f"/usr/local/sbin/{f}", (SPIKE_ROOT / "guest" / f).read_bytes(), "0755")
        vm.agent.check("hs-stub-setup", 120)
        meta["guest"] = vm.agent.check(
            "set -e; . /etc/os-release; echo \"$PRETTY_NAME\"; uname -r; git --version;"
            " curl --version | head -1; openssl version;"
            " runuser -u runner -- /home/runner/actions-runner/bin/Runner.Listener --version;"
            " ls /home/runner/actions-runner/externals")
        # Warm the guest's page cache with what a job start touches first.
        vm.agent.check("runuser -u runner -- /home/runner/actions-runner/bin/Runner.Listener --version", 120)
        vm.agent.check("sync")
        meta["park_s"] = round(vm.park(meta["snapshot"]), 3)
    except BaseException:
        vm.stop()
        stub.stop()
        raise
    stub.stop()
    for f in [disk, mem, *Path(meta["snapshot"]).iterdir()]:
        os.chmod(f, 0o444)
    (TPL / "template.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))


# --- one job on one clone -----------------------------------------------------


def load_host():
    with open("/proc/loadavg") as f:
        return {"loadavg": f.read().split()[:3]}


def probe(vm, cmds):
    out = {}
    for name, c in cmds.items():
        rc, text = vm.agent.call(f"timeout 15 bash -c {json.dumps(c)} 2>&1", 30)
        out[name] = {"rc": rc, "out": text[-600:]}
    return out


NET_PROBES = {
    "dns_github": "getent ahosts github.com",
    "https_github": "curl -sS -m 8 -o /dev/null -w '%{http_code}' https://github.com",
    "https_github_ip": "curl -sS -m 8 -k -o /dev/null -w '%{http_code}' https://140.82.112.3",
    "https_codeload": "curl -sS -m 8 -o /dev/null https://codeload.github.com",
    "https_actions": "curl -sS -m 8 -o /dev/null https://broker.actions.githubusercontent.com/health",
    "stub_health": "curl -sS -m 8 https://hotstage.localhost/_broker/health",
}
NAME_PROBES = {
    "getent_hotstage": "getent ahosts hotstage.localhost",
    "curl_hotstage_no_fwd": "curl -sS -m 8 -v https://hotstage.localhost/_broker/health 2>&1 | grep -E 'Trying|Connected|ok|Failed' | head -4",
    "curl_resolve_ip": "curl -sS -m 8 --resolve hotstage.localhost:443:10.0.2.100 https://hotstage.localhost/_broker/health",
}


def one_run(stub, case, i, a):
    tpl = json.loads((TPL / "template.json").read_text())
    name = f"stub-{case}-{i}-{secrets.token_hex(2)}"
    rn = stub.call("POST", "/runners", {"name": name, "server_url": a.server_url})
    jit = rn.pop("jitconfig")
    spec = {"runner": rn["id"], "case": case, "timeout_minutes": a.timeout_min,
            "fail_renew": a.fail_renew, "fail_renew_count": a.fail_renew_count,
            "sleep_seconds": a.sleep, "drop": a.drop or []}
    job = stub.call("POST", "/jobs", spec)["id"]
    r = {"run": i, "case": case, "runner": rn["id"], "job": job, "spec": spec, "host_before": load_host()}
    vm = StubVm("qemu", f"stub-{a.label or case}-{i}")
    t0 = time.time()
    r["t0_epoch"] = t0
    try:
        disk = vm.dir / "disk.raw"
        reflink(tpl["disk"], disk)
        vm.restore(tpl, disk)
        vm.agent.ping(60)
        seed = base64.b64encode(secrets.token_bytes(64)).decode()
        r["hook_steps"] = vm.agent.check(f"hs-identity {name} {uuid.uuid4().hex} {time.time():.6f} {seed}")
        h0 = time.time()
        g = float(vm.agent.check("date +%s.%N"))
        h1 = time.time()
        r["guest_clock_offset_s"] = round(g - (h0 + h1) / 2, 4)  # guest minus host
        if a.no_fwd:
            vm.agent.check("systemctl stop hs-stub-fwd.socket hs-stub-fwd.service")
            r["name_probes"] = probe(vm, NAME_PROBES)
        r["t_hook_done"] = round(time.time() - t0, 3)
        vm.agent.put("/run/hs-jit", jit)
        del jit
        vm.agent.check("hs-stub-runner /run/hs-jit")
        r["t_runner_started"] = round(time.time() - t0, 3)
        if a.cancel_after is not None:
            end = time.time() + 120
            while time.time() < end:
                s = stub.call("GET", f"/jobs/{job}")
                if "step2_reported" in s["times"]:
                    break
                time.sleep(0.2)
            time.sleep(a.cancel_after)
            stub.call("POST", f"/jobs/{job}/cancel")
            r["t_cancel_requested"] = round(time.time() - t0, 3)
        s = stub.call("GET", f"/jobs/{job}?wait={a.wait}", timeout=a.wait + 30)
        r["listening"] = (vm.agent.wait_event("listening", 1) or {}).get("t")
        exit_ev = vm.agent.wait_event("runner-exit", 30)
        r["runner_exited"] = exit_ev is not None
        r["runner_log"] = vm.agent.check("cat /run/hs-runner.log 2>/dev/null || true")
        if a.probe:
            r["net_probes"] = probe(vm, NET_PROBES)
        keep = STUB / "diag" / f"{case}-{i}-{job}"
        keep.mkdir(parents=True, exist_ok=True)
        rc, diag = vm.agent.call("cd /home/runner/actions-runner/_diag 2>/dev/null && tar -cz . | base64 -w0", 60)
        if rc == 0 and diag:
            (keep / "diag.tar.gz").write_bytes(base64.b64decode(diag))
    finally:
        vm.remove(keep_logs=False)
        shutil.rmtree(vm.dir, ignore_errors=True)
        stub.call("DELETE", f"/runners/{rn['id']}")
    t = s["times"]
    r["state"] = s["state"]
    r["conclusion"] = (s.get("completejob") or {}).get("conclusion")
    r["to_first_step_s"] = rel(t.get("step2_started_runner_clock"), t0, -r["guest_clock_offset_s"])
    r["to_first_step_reported_s"] = rel(t.get("step2_reported"), t0)
    r["to_done_s"] = rel(t.get("completed"), t0)
    r["stub"] = {k: v for k, v in s.items() if k not in ("dir",)}
    r["stub"]["times"] = {k: rel(v, t0) for k, v in t.items()}
    return r


def rel(t, t0, adj=0.0):
    return None if t is None else round(t + adj - t0, 3)


def requests_since(t0, t1):
    out = []
    with open(STATE / "requests.jsonl") as f:
        for line in f:
            e = json.loads(line)
            if t0 <= e["t"] <= t1:
                e["t"] = round(e["t"] - t0, 3)
                out.append(e)
    return out


def pct(xs, p):
    xs = sorted(xs)
    return xs[max(0, min(len(xs) - 1, round(p / 100 * (len(xs) - 1))))]


def show(r):
    keys = ("run", "case", "state", "conclusion", "to_first_step_s", "to_first_step_reported_s", "to_done_s")
    print(json.dumps({"label": r.get("label"), **{k: r.get(k) for k in keys}}), flush=True)


def save(label, case, runs):
    out = {"case": case, "label": label, "runs": runs, "mem_gib": hsvm.MEM_GIB, "cpus": hsvm.CPUS}
    if len(runs) > 1:
        out["summary"] = {
            k: {"median": round(statistics.median(xs), 3), "p95": round(pct(xs, 95), 3),
                "min": min(xs), "max": max(xs), "n": len(xs)}
            for k in ("to_first_step_s", "to_first_step_reported_s", "to_done_s")
            if (xs := [r[k] for r in runs if r.get(k) is not None])
        }
        print(json.dumps(out["summary"], indent=2))
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / f"{label}.json").write_text(json.dumps(out, indent=2) + "\n")


def need_template():
    if not (TPL / "template.json").exists():
        sys.exit("no template: run 'driver.py template' first")


def cmd_run(a):
    """Runs one after another: the timed runs must not overlap."""
    need_template()
    stub = Stub(a.poll_hold)
    runs = []
    try:
        for i in range(a.runs):
            r = one_run(stub, a.case, i, a)
            r["requests"] = requests_since(r["t0_epoch"], time.time())
            r["label"] = a.label or a.case
            runs.append(r)
            show(r)
    finally:
        stub.stop()
    save(a.label or a.case, a.case, runs)


def cmd_batch(a):
    """Several single runs at once on one stub, for the tests that mostly
    wait (cancel, timeout, renew). Never used for timings."""
    need_template()
    jobs = [RUN_PARSER.parse_args(s.split()) for s in a.specs]
    for j in jobs:
        j.label = j.label or j.case
    stub = Stub(a.poll_hold)

    def go(j):
        r = one_run(stub, j.case, 0, j)
        reqs = requests_since(r["t0_epoch"], time.time())
        r["requests"] = [e for e in reqs if e.get("job") in (None, r["job"])]
        r["label"] = j.label
        r["concurrent_with"] = [x.label for x in jobs if x is not j]
        show(r)
        save(j.label, j.case, [r])

    try:
        with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
            for f in [pool.submit(go, j) for j in jobs]:
                f.result()
    finally:
        stub.stop()


def cmd_cleanup(a):
    vms = RUNS / "vms"
    for d in sorted(vms.glob("stub-*")) if vms.exists() else []:
        shutil.rmtree(d)
        print(f"removed {d}")
    if TPL.exists():
        shutil.rmtree(TPL)
        print(f"removed {TPL}")


def add_run_args(r):
    r.add_argument("case", choices=["hello", "checkout", "fail", "outputs", "sleep"])
    r.add_argument("--runs", type=int, default=1)
    r.add_argument("--label", default="")
    r.add_argument("--timeout-min", type=float, default=0)
    r.add_argument("--fail-renew", type=int, default=0)
    r.add_argument("--fail-renew-count", type=int, default=1)
    r.add_argument("--sleep", type=int, default=0)
    r.add_argument("--cancel-after", type=float)
    r.add_argument("--drop", action="append")
    r.add_argument("--server-url", default="different", choices=["different", "same", "empty"])
    r.add_argument("--poll-hold", default="50s")
    r.add_argument("--wait", type=int, default=240)
    r.add_argument("--probe", action="store_true", help="probe the guest's network after the job")
    r.add_argument("--no-fwd", action="store_true", help="stop the loopback forwarder first")


RUN_PARSER = argparse.ArgumentParser(prog="batch spec")
add_run_args(RUN_PARSER)


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("template")
    sub.add_parser("cleanup")
    add_run_args(sub.add_parser("run"))
    b = sub.add_parser("batch", help='e.g. batch "sleep --label cancel --cancel-after 5" "fail"')
    b.add_argument("specs", nargs="+")
    b.add_argument("--poll-hold", default="50s")
    a = p.parse_args()
    {"template": cmd_template, "run": cmd_run, "batch": cmd_batch, "cleanup": cmd_cleanup}[a.cmd](a)


if __name__ == "__main__":
    main()
