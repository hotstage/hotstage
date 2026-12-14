"""Cold boots, templates and clones, timed from the host.

  bench.py cold     --backend qemu|ch --runs N
  bench.py template --backend qemu|ch --variant A|B
  bench.py clone    --backend qemu|ch --variant A|B --runs N
  bench.py job      --backend qemu|ch --variant A|B|cold   (one real GitHub job)

Variant A parks the template before the runner is configured; variant B
parks it with an unmodified runner already listening under a template
registration. Every run registers its own JIT runner and removes it after.
Results go to $HS_SPIKE_DIR/runs/results/<name>.json.
"""

import argparse
import base64
import json
import os
import secrets
import statistics
import sys
import time
import uuid
from pathlib import Path

import ghapi
from hsvm import IMAGES, RUNS, Vm, make_seed, now, reflink

RESULTS = RUNS / "results"
TEMPLATES = RUNS / "templates"
LABEL = "hotstage-spike"


def save(name, data):
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / f"{name}.json").write_text(json.dumps(data, indent=1))


def load_host():
    with open("/proc/loadavg") as f:
        load = f.read().split()[:3]
    mem = {}
    with open("/proc/meminfo") as f:
        for line in f:
            k, v = line.split(":")
            mem[k] = int(v.split()[0]) // 1024
    return {
        "loadavg": load,
        "mem_available_mib": mem["MemAvailable"],
        "swap_used_mib": mem["SwapTotal"] - mem["SwapFree"],
    }


def pct(xs, p):
    xs = sorted(xs)
    k = max(0, min(len(xs) - 1, round(p / 100 * (len(xs) - 1))))
    return xs[k]


def summary(runs, keys):
    out = {}
    for k in keys:
        xs = [r[k] for r in runs if r.get(k) is not None]
        if xs:
            out[k] = {
                "median": round(statistics.median(xs), 3),
                "p95": round(pct(xs, 95), 3),
                "min": round(min(xs), 3),
                "max": round(max(xs), 3),
                "n": len(xs),
            }
    return out


def register(tag):
    name = f"hs-{tag}-{secrets.token_hex(3)}"
    rid, jit = ghapi.jit_config(name, ["self-hosted", LABEL, name])
    return name, rid, jit


def start_runner(vm, jit):
    """Hand the JIT config to the guest and start the unmodified runner.
    Returns the host time at which the command was sent."""
    t = now()
    vm.agent.put("/run/hs-jit", jit)
    vm.agent.check("hs-runner /run/hs-jit")
    return t


def wait_docker(vm):
    vm.agent.check("until systemctl is-active -q docker; do sleep 0.02; done", 120)
    return now()


def rel(vm, t):
    return None if t is None else round(t - vm.t["create"], 3)


def ev(vm, name, timeout, since=0.0):
    e = vm.agent.wait_event(name, timeout, since)
    return None if e is None else e["t"]


# --- cold boot -------------------------------------------------------------


def blockstats(vm):
    """Bytes the guest has read from and written to each disk (QEMU only):
    how much of the image a boot or a job actually touches."""
    out = {}
    for d in vm.qmp.cmd("query-blockstats"):
        s = d.get("stats", {})
        out[d.get("device") or d.get("qdev", "?")] = {
            "rd_mib": round(s.get("rd_bytes", 0) / 2**20, 1),
            "wr_mib": round(s.get("wr_bytes", 0) / 2**20, 1),
        }
    return out


def cold_once(backend, i, keep=False, keep_runner=False):
    vm = Vm(backend, f"cold-{backend}-{i}")
    name, rid, jit = register(f"cold-{backend}")
    try:
        disk = vm.dir / "disk.raw"
        t = now()
        reflink(IMAGES / "base.raw", disk)
        seed = vm.dir / "seed.img"
        make_seed(seed, f"{name}", name, static_net=(backend == "ch"))
        prep = now() - t
        vm.boot(disk, seed)
        hello = ev(vm, "hello", 120)
        sent = start_runner(vm, jit)
        docker = wait_docker(vm)
        listening = ev(vm, "listening", 180)
        r = {
            "run": i,
            "prep_s": round(prep, 3),
            "agent": rel(vm, hello),
            "jit_sent": rel(vm, sent),
            "net_online": rel(vm, ev(vm, "net-online", 1)),
            "docker_active": rel(vm, docker),
            "listening": rel(vm, listening),
        }
        r["ready"] = max(r["listening"], r["docker_active"]) if listening else None
        if vm.qmp:
            r["blockstats"] = blockstats(vm)
        r["runner_name"], r["runner_id"] = name, rid
        return r, vm
    finally:
        if not keep_runner:
            ghapi.delete_runner(rid)
        if not keep:
            vm.remove()


def cmd_cold(a):
    runs = []
    for i in range(a.runs):
        r, _ = cold_once(a.backend, i)
        r["host"] = load_host()
        print(json.dumps(r), flush=True)
        runs.append(r)
    keys = ["agent", "net_online", "docker_active", "listening", "ready"]
    save(f"cold-{a.backend}", {"runs": runs, "summary": summary(runs, keys)})
    print(json.dumps(summary(runs, keys), indent=1))


# --- template --------------------------------------------------------------


def tpl_dir(backend, variant):
    return TEMPLATES / f"{backend}-{variant}"


def cmd_template(a):
    d = tpl_dir(a.backend, a.variant)
    if d.exists():
        sys.exit(f"{d} exists; remove it to rebuild the template")
    d.mkdir(parents=True)
    vm = Vm(a.backend, f"tpl-{a.backend}-{a.variant}", root=d)
    disk, seed, mem = d / "disk.raw", d / "seed.img", d / "mem"
    reflink(IMAGES / "base.raw", disk)
    make_seed(seed, f"hs-tpl-{a.backend}-{a.variant}", "hs-template", static_net=(a.backend == "ch"))
    meta = {
        "backend": a.backend,
        "variant": a.variant,
        "disk": str(disk),
        "seed": str(seed),
        "snapshot": str(d / "snapshot"),
    }
    try:
        vm.boot(disk, seed, mem_backend=mem if a.backend == "qemu" else None)
        if ev(vm, "hello", 120) is None:
            raise RuntimeError("the guest agent never said hello")
        if a.backend == "qemu":
            meta["mem"] = str(mem)
        vm.agent.check(
            "cloud-init status --wait >/dev/null; systemctl is-system-running --wait"
            " >/dev/null; until systemctl is-active -q docker; do sleep 0.1; done",
            300,
        )
        meta["booted_s"] = round(now() - vm.t["create"], 3)
        # Warm the guest's page cache with what a job start touches first.
        vm.agent.check(
            "docker info >/dev/null; runuser -u runner -- "
            "/home/runner/actions-runner/bin/Runner.Listener --version",
            120,
        )
        if a.variant == "B":
            name, rid, jit = register(f"tpl-{a.backend}-B")
            meta.update(template_runner=name, template_runner_id=rid)
            start_runner(vm, jit)
            if ev(vm, "listening", 180) is None:
                raise RuntimeError("template runner never listened")
            time.sleep(5)  # let the first long poll settle
        vm.agent.check("sync")
        meta["host_before_park"] = load_host()
        meta["park_s"] = round(vm.park(meta["snapshot"]), 3)
    except BaseException:
        vm.stop()
        raise
    for f in [disk, mem, *Path(meta["snapshot"]).iterdir()]:
        if f.exists():
            os.chmod(f, 0o444)
    meta["snapshot_bytes"] = {
        f.name: [f.stat().st_size, f.stat().st_blocks * 512]
        for f in [*Path(meta["snapshot"]).iterdir(), *([mem] if mem.exists() else [])]
    }
    (d / "template.json").write_text(json.dumps(meta, indent=1))
    print(json.dumps(meta, indent=1))


# --- clones ----------------------------------------------------------------


def identity_args(name):
    seed = base64.b64encode(secrets.token_bytes(64)).decode()
    return f"hs-identity {name} {uuid.uuid4().hex} {time.time():.6f} {seed}"


def clone_once(
    tpl, i, keep=False, uniq_before=False, root=None, register_runner=True, hook=True, keep_runner=False
):
    backend, variant = tpl["backend"], tpl["variant"]
    vm = Vm(backend, f"clone-{backend}-{variant}-{i}", root=root)
    name, rid, jit = register(f"clone-{backend}-{variant}") if register_runner else (f"c{i}", None, None)
    r = {"run": i}
    try:
        disk = vm.dir / "disk.raw"
        t = now()
        reflink(tpl["disk"], disk)
        r["disk_s"] = round(now() - t, 3)
        vm.restore(tpl, disk)
        r["agent"] = rel(vm, vm.agent.ping(60))
        r["restored"] = rel(vm, vm.t.get("restored"))
        if uniq_before:
            r["uniq_before"] = vm.agent.check("hs-uniq")
        if hook:
            r["hook_steps"] = vm.agent.check(identity_args(name))
            r["hook_done"] = rel(vm, now())
        if variant == "B" and jit:
            r["old_runner"] = vm.agent.check("pgrep -fc '[R]unner.Listener' || true").strip()
            # Stop the template's runner: its whole session (hs-runner's setsid),
            # found through the listener. "[R]" keeps pgrep from matching itself.
            vm.agent.check(
                "p=$(pgrep -f '[R]unner.Listener' | head -1); "
                '[ -n "$p" ] && pkill -s "$(ps -o sid= -p "$p" | tr -d \' \')"; '
                "while pgrep -f '[R]unner.Listener' >/dev/null; do sleep 0.02; done; "
                "rm -f /home/runner/actions-runner/.runner /home/runner/actions-runner/.credentials*"
            )
            r["old_runner_stopped"] = rel(vm, now())
        if jit:
            since = now()
            r["jit_sent"] = rel(vm, start_runner(vm, jit))
            r["listening"] = rel(vm, ev(vm, "listening", 180, since))
            r["ready"] = r["listening"]
        r["runner_name"], r["runner_id"] = name, rid
        return r, vm
    finally:
        if rid and not keep_runner:
            ghapi.delete_runner(rid)
        if not keep:
            vm.remove()


def load_tpl(backend, variant):
    return json.loads((tpl_dir(backend, variant) / "template.json").read_text())


def cmd_clone(a):
    tpl = load_tpl(a.backend, a.variant)
    runs = []
    for i in range(a.runs):
        r, _ = clone_once(tpl, i)
        r["host"] = load_host()
        print(json.dumps({k: v for k, v in r.items() if k != "hook_steps"}), flush=True)
        runs.append(r)
    keys = ["disk_s", "restored", "agent", "hook_done", "listening", "ready"]
    save(f"clone-{a.backend}-{a.variant}", {"runs": runs, "summary": summary(runs, keys)})
    print(json.dumps(summary(runs, keys), indent=1))


# --- one real job on GitHub -------------------------------------------------


def cmd_job(a):
    """Bring up one runner (clone or cold boot), dispatch the spike workflow to
    it, and wait for the job to finish. Uses one workflow_dispatch."""
    if a.variant == "cold":
        r, vm = cold_once(a.backend, "job", keep=True, keep_runner=True)
    else:
        r, vm = clone_once(load_tpl(a.backend, a.variant), "job", keep=True, keep_runner=True)
    try:
        name = r["runner_name"]
        t = now()
        run_id = ghapi.dispatch("spike.yml", "main", {"target": name})
        done = ev(vm, "job-done", 600, t)
        r.update(
            runner_name=name,
            run_id=run_id,
            job_done=rel(vm, done),
            dispatch_to_done_s=round(done - t, 3) if done else None,
        )
        for _ in range(60):
            run = ghapi.run(run_id)
            if run["status"] == "completed":
                break
            time.sleep(5)
        r["conclusion"] = run["conclusion"]
        r["html_url"] = run["html_url"]
        r["jobs"] = [
            {
                "name": j["name"],
                "runner_name": j["runner_name"],
                "conclusion": j["conclusion"],
                "started_at": j["started_at"],
                "completed_at": j["completed_at"],
                "steps": [
                    (s["name"], s["conclusion"], s["started_at"], s["completed_at"]) for s in j["steps"]
                ],
            }
            for j in ghapi.jobs(run_id)
        ]
        r["runner_log"] = vm.agent.check("cat /run/hs-runner.log")
    finally:
        ghapi.delete_runner(r["runner_id"])
        vm.remove()
    save(f"job-{a.backend}-{a.variant}", r)
    print(json.dumps(r, indent=1))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("cmd", choices=["cold", "template", "clone", "job"])
    p.add_argument("--backend", choices=["qemu", "ch"], required=True)
    p.add_argument("--variant", default="A", choices=["A", "B", "cold"])
    p.add_argument("--runs", type=int, default=10)
    a = p.parse_args()
    {"cold": cmd_cold, "template": cmd_template, "clone": cmd_clone, "job": cmd_job}[a.cmd](a)


if __name__ == "__main__":
    main()
