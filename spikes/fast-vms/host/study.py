"""Uniqueness, clone-versus-cold-boot state, and density studies.

  study.py uniq    --backend qemu|ch [--variant A|B]
  study.py state   --backend qemu|ch           (cold boot, clone A, clone B)
  study.py density --backend qemu|ch --sizes 1,2,4,8 [--workload-at 8]

Results go to $HS_SPIKE_DIR/runs/results/. Memory figures come from
/proc/<pid>/smaps_rollup of each VMM process (no root needed).
"""

import argparse
import sys
import base64
import hashlib
import json
import tarfile
import io
import time
from concurrent.futures import ThreadPoolExecutor

import bench
from bench import RESULTS, clone_once, cold_once, load_host, load_tpl, save
from hsvm import now


def kv(text):
    return dict(line.split("=", 1) for line in text.splitlines() if "=" in line)


def probe(vm):
    """hs-uniq plus the host's wall clock at the reply, for the clock offset."""
    t0 = time.time()
    out = kv(vm.agent.check("hs-uniq"))
    t1 = time.time()
    out["clock_offset_s"] = round(float(out["epoch"]) - (t0 + t1) / 2, 3)
    return out


def cmd_uniq(a):
    """Three clones at once: clone 0 gets no hook, clones 1 and 2 get it.
    Each is probed just after restore and again 60 s later. Two cold boots
    give the reference."""
    tpl = load_tpl(a.backend, a.variant)
    res = {"template": tpl["snapshot"], "clones": [], "cold": []}
    with ThreadPoolExecutor(3) as ex:
        res["clones"] = list(ex.map(lambda i: _clone_probe(tpl, i), range(3)))
    for i in range(2):
        r, vm = cold_once(a.backend, f"u{i}", keep=True)
        try:
            res["cold"].append(probe(vm))
        finally:
            vm.remove()
    save(f"uniq-{a.backend}-{a.variant}", res)
    print(json.dumps(res, indent=1))


def _clone_probe(tpl, i):
    r, vm = clone_once(tpl, f"u{i}", keep=True, uniq_before=True, register_runner=False, hook=i > 0)
    try:
        rec = {
            "clone": i,
            "hook": i > 0,
            "at_restore": kv(r["uniq_before"]),
            "hook_steps": r.get("hook_steps"),
        }
        rec["after_hook"] = probe(vm)
        rec["dmesg_vmgenid"] = vm.agent.check("dmesg | grep -iE 'vmgenid|virtual machine fork|crng' || true")
        time.sleep(60)
        rec["after_60s"] = probe(vm)
        return rec
    finally:
        vm.remove()


# --- clone versus cold boot ---------------------------------------------------


def collect_state(vm):
    blob = vm.agent.check("hs-state /run/hs-state", 300)
    files = {}
    with tarfile.open(fileobj=io.BytesIO(base64.b64decode(blob))) as t:
        for m in t.getmembers():
            if m.isfile():
                files[m.name.lstrip("./")] = t.extractfile(m).read().decode(errors="replace")
    return files


def cmd_state(a):
    """Collect hs-state from a cold boot and from clones of templates A and B,
    each with the runner listening, and store them for diffing (diffstate.py)."""
    out = {}
    for name in ("cold", "cold2"):  # two fresh boots: the noise baseline
        r, vm = cold_once(a.backend, name, keep=True)
        try:
            out[name] = collect_state(vm)
        finally:
            vm.remove()
    for variant in ("A", "B"):
        try:
            tpl = load_tpl(a.backend, variant)
        except FileNotFoundError:
            continue
        r, vm = clone_once(tpl, "state", keep=True)
        try:
            out[f"clone-{variant}"] = collect_state(vm)
        finally:
            vm.remove()
    d = RESULTS / f"state-{a.backend}"
    for name, files in out.items():
        for fname, text in files.items():
            p = d / name / fname
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
    print("state written to", d)


# --- density ------------------------------------------------------------------


def smaps(pid):
    vals = {}
    try:
        with open(f"/proc/{pid}/smaps_rollup") as f:
            for line in f:
                parts = line.split()
                if len(parts) >= 3 and parts[1].isdigit():
                    vals[parts[0].rstrip(":")] = int(parts[1]) // 1024
    except FileNotFoundError:
        pass
    return vals


def vmm_pid(vm):
    """The QEMU or cloud-hypervisor process (not pasta or the wrapper)."""
    for pid in vm.pids():
        try:
            comm = open(f"/proc/{pid}/comm").read().strip()
        except FileNotFoundError:
            continue
        if comm.startswith(("qemu-system", "cloud-hyperviso", "vmm")):
            return pid
    return None


def memory(vms):
    per = []
    for vm in vms:
        s = smaps(vmm_pid(vm))
        per.append(
            {
                k: s.get(k, 0)
                for k in (
                    "Rss",
                    "Pss",
                    "Shared_Clean",
                    "Shared_Dirty",
                    "Private_Clean",
                    "Private_Dirty",
                    "Anonymous",
                    "Swap",
                )
            }
        )
    tot = {k: sum(p[k] for p in per) for k in per[0]} if per else {}
    return {"per_vm_mib": per, "total_mib": tot, "host": load_host(), "meminfo_cached_mib": cached()}


def cached():
    with open("/proc/meminfo") as f:
        for line in f:
            if line.startswith("Cached:"):
                return int(line.split()[1]) // 1024
    return None


def cmd_density(a):
    tpl = load_tpl(a.backend, "A")
    sizes = [int(x) for x in a.sizes.split(",")]
    res = {"backend": a.backend, "template": tpl["snapshot"], "rounds": []}
    for n in sizes:
        if load_host()["mem_available_mib"] < 12000:
            print("stopping: under 12 GiB available on the host")
            break
        base = load_host()
        t0 = now()
        with ThreadPoolExecutor(n) as ex:
            got = list(
                ex.map(
                    lambda i: clone_once(tpl, f"d{n}-{i}", keep=True, root=bench.RUNS / "density"), range(n)
                )
            )
        runs, vms = [g[0] for g in got], [g[1] for g in got]
        rnd = {
            "n": n,
            "host_before": base,
            "wall_s": round(now() - t0, 3),
            "listening": [r.get("listening") for r in runs],
            "agent": [r.get("agent") for r in runs],
        }
        time.sleep(10)
        rnd["mem_idle"] = memory(vms)
        if a.workload_at and n in [int(x) for x in a.workload_at.split(",")]:
            t1 = now()
            with ThreadPoolExecutor(n) as ex:
                outs = list(ex.map(lambda vm: vm.agent.call("runuser -l runner -c hs-workload", 1800), vms))
            rnd["workload_s"] = round(now() - t1, 3)
            rnd["workload_out"] = [o[1][-400:] for o in outs]
            rnd["workload_rc"] = [o[0] for o in outs]
            time.sleep(10)
            rnd["mem_after_job"] = memory(vms)
            rnd["blockstats_after_job"] = [bench.blockstats(vm) for vm in vms if vm.qmp]
        for vm in vms:
            vm.remove()
        res["rounds"].append(rnd)
        print(json.dumps({k: v for k, v in rnd.items() if k != "workload_out"}), flush=True)
    save(f"density-{a.backend}", res)


def cmd_cold_mem(a):
    """Memory of one cold-booted VM, idle and after the workload: the
    no-sharing reference for the density study."""
    r, vm = cold_once(a.backend, "mem", keep=True)
    try:
        time.sleep(10)
        out = {"idle": memory([vm])}
        rc, o = vm.agent.call("runuser -l runner -c hs-workload", 1800)
        time.sleep(10)
        out["after_job"] = memory([vm])
        out["workload_rc"], out["workload_out"] = rc, o[-400:]
    finally:
        vm.remove()
    save(f"cold-mem-{a.backend}", out)
    print(json.dumps(out, indent=1))


# --- host page cache: reflink copies against qcow2 overlays -------------------


def cmd_pagecache(a):
    """Two VMs on the same image read the same files. With reflink copies each
    VM's disk is its own inode, so the host caches the data twice; with qcow2
    overlays both read one backing file. Records host Cached before and after,
    and the guest read times. Starts from a cold host cache (evict.py)."""
    import subprocess
    from hsvm import IMAGES, Vm, make_seed, reflink

    img = IMAGES / a.image
    res = {"image": str(img), "read": a.read, "modes": {}}
    for mode in ("reflink", "qcow2"):
        vms = []
        try:
            for i in range(2):
                vm = Vm("qemu", f"pc-{mode}-{i}", root=bench.RUNS / "pagecache")
                if mode == "reflink":
                    disk, fmt = vm.dir / "disk.raw", "raw"
                    reflink(img, disk)
                else:
                    disk, fmt = vm.dir / "disk.qcow2", "qcow2"
                    subprocess.run(
                        ["qemu-img", "create", "-q", "-f", "qcow2", "-F", "raw", "-b", str(img), str(disk)],
                        check=True,
                    )
                seed = vm.dir / "seed.img"
                make_seed(seed, f"pc-{mode}-{i}", f"pc{i}")
                vms.append((vm, disk, seed, fmt))
            files = [str(img)] + [str(v[1]) for v in vms if v[3] == "raw"]
            ev_out = subprocess.run(
                [sys.executable, str(bench.Path(__file__).parent / "evict.py"), *files],
                capture_output=True,
                text=True,
            ).stdout.strip()
            for vm, disk, seed, fmt in vms:
                vm.boot(disk, seed, fmt=fmt)
            for vm, *_ in vms:
                # Commands sent before the agent's hello are dropped by the guest.
                if not vm.agent.wait_event("hello", 180):
                    raise TimeoutError(f"{vm.name}: no hello from the guest agent")
                vm.agent.check("systemctl is-system-running --wait >/dev/null || true", 300)
            before = cached()
            t0 = now()
            with ThreadPoolExecutor(2) as ex:
                outs = list(
                    ex.map(
                        lambda v: v[0].agent.check(
                            f"s=$(cut -d' ' -f1 /proc/uptime); tar -cf - {a.read} 2>/dev/null | wc -c; "
                            "echo $s $(cut -d' ' -f1 /proc/uptime)",
                            1800,
                        ),
                        vms,
                    )
                )
            res["modes"][mode] = {
                "evict": ev_out,
                "cached_before_mib": before,
                "cached_after_mib": cached(),
                "wall_s": round(now() - t0, 3),
                "guest": outs,
                "mem": memory([v[0] for v in vms]),
            }
            print(
                mode,
                json.dumps(res["modes"][mode]["guest"]),
                res["modes"][mode]["cached_after_mib"] - before,
                flush=True,
            )
        finally:
            for vm, *_ in vms:
                vm.remove(keep_logs=True)
    save(f"pagecache-{a.image.split('.')[0]}", res)


# --- variant B: does a parked, listening runner recover after restore? --------


def cmd_brecover(a):
    """Restore two clones of template B at once and leave the template's runner
    running in both (same registration, same session). Watch the runner's
    output and its _diag log for a.watch seconds, and ask GitHub how it sees
    the template runner."""
    import ghapi

    tpl = load_tpl(a.backend, "B")
    got = []
    for i in range(2):
        got.append(clone_once(tpl, f"br{i}", keep=True, register_runner=False))
    vms = [g[1] for g in got]
    res = {"template_runner": tpl.get("template_runner"), "clones": [], "github": []}
    try:
        t0 = now()
        while now() - t0 < a.watch:
            runners = [r for r in ghapi.list_runners() if r["id"] == tpl.get("template_runner_id")]
            res["github"].append(
                {"t": round(now() - t0, 1), "runner": [(r["status"], r["busy"]) for r in runners]}
            )
            time.sleep(15)
        for i, vm in enumerate(vms):
            res["clones"].append(
                {
                    "clone": i,
                    # A count only: the runner's command line holds its JIT config.
                    "runner_alive": vm.agent.check("pgrep -fc '[R]unner.Listener' || true").strip(),
                    "stdout": vm.agent.check("cat /run/hs-runner.log"),
                    "diag_tail": vm.agent.check(
                        "tail -n 60 $(ls -t /home/runner/actions-runner/_diag/Runner_*.log | head -1)"
                    ),
                    "events": [e for e in vm.agent.events if e["t"] >= t0],
                }
            )
    finally:
        for vm in vms:
            vm.remove()
    save(f"brecover-{a.backend}", res)
    print(json.dumps(res["github"]), flush=True)
    for c in res["clones"]:
        print(c["clone"], c["runner_alive"], c["stdout"][-600:], sep="\n")


def cmd_secrets(a):
    """Kernel secrets made at boot that the hook does not touch: are they the
    same in two clones of one template? (TCP Fast Open server key, boot_id.)"""
    tpl = load_tpl(a.backend, a.variant)
    probe = "sysctl -n net.ipv4.tcp_fastopen_key; cat /proc/sys/kernel/random/boot_id"
    with ThreadPoolExecutor(2) as ex:
        got = list(
            ex.map(
                lambda i: clone_once(
                    tpl, f"s{i}", keep=True, register_runner=False, root=bench.RUNS / "secrets"
                ),
                range(2),
            )
        )
    vms = [g[1] for g in got]
    try:
        vals = [vm.agent.check(probe).split() for vm in vms]
    finally:
        for vm in vms:
            vm.remove()
    # Record only whether they match and a short fingerprint, not the key itself.
    fp = [[hashlib.sha256(v.encode()).hexdigest()[:12] for v in pair] for pair in vals]
    res = {
        "backend": a.backend,
        "tfo_key_same": vals[0][0] == vals[1][0],
        "boot_id_same": vals[0][1] == vals[1][1],
        "sha256_prefixes": fp,
    }
    save(f"secrets-{a.backend}", res)
    print(json.dumps(res))


def main():
    p = argparse.ArgumentParser()
    p.add_argument(
        "cmd", choices=["uniq", "state", "density", "cold-mem", "pagecache", "brecover", "secrets"]
    )
    p.add_argument("--backend", choices=["qemu", "ch"], required=True)
    p.add_argument("--variant", default="A", choices=["A", "B"])
    p.add_argument("--sizes", default="1,2,4,8")
    p.add_argument("--workload-at", default="1,8")
    p.add_argument("--image", default="padded.raw")
    p.add_argument("--watch", type=int, default=300)
    p.add_argument("--read", default="/opt/pad/rustup")
    a = p.parse_args()
    {
        "uniq": cmd_uniq,
        "state": cmd_state,
        "density": cmd_density,
        "cold-mem": cmd_cold_mem,
        "pagecache": cmd_pagecache,
        "brecover": cmd_brecover,
        "secrets": cmd_secrets,
    }[a.cmd](a)


if __name__ == "__main__":
    main()
