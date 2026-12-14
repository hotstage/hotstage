"""Diff the state collected by `study.py state`: a cold boot against clones.

  diffstate.py <results/state-BACKEND dir>

For each file hs-state wrote (dpkg, units, mounts, /etc hashes, sysctl and
so on) it prints the lines only in the cold boot and only in each clone.
Values that differ between any two boots (counters, timestamps, random
UUIDs) are listed separately as volatile, by sysctl key, so the remaining
differences are the ones a clone adds.
"""

import json
import sys
from pathlib import Path

# sysctl keys whose values change on every boot or every read.
VOLATILE_SYSCTL = (
    "kernel.random.",
    "fs.dentry-state",
    "fs.inode-",
    "fs.file-nr",
    "fs.quota.",
    "kernel.ns_last_pid",
    "kernel.pty.nr",
    "net.netfilter.",
    "kernel.sched_domain",
    "fs.aio-nr",
    "kernel.tainted",
)


def lines(p):
    return p.read_text().splitlines() if p.exists() else []


def keyed(rows, sep):
    out = {}
    for r in rows:
        k, _, v = r.partition(sep)
        out[k.strip()] = v.strip()
    return out


def diff_sets(a, b):
    sa, sb = set(a), set(b)
    return sorted(sa - sb), sorted(sb - sa)


def compare(cold_dir, clone_dir):
    report = {}
    for f in sorted(p.name for p in cold_dir.iterdir()):
        a, b = lines(cold_dir / f), lines(clone_dir / f)
        if f == "sysctl.txt":
            ka, kb = keyed(a, "="), keyed(b, "=")
            changed = sorted(k for k in ka.keys() & kb.keys() if ka[k] != kb[k])
            report[f] = {
                "changed": [k for k in changed if not k.startswith(VOLATILE_SYSCTL)],
                "volatile": [k for k in changed if k.startswith(VOLATILE_SYSCTL)],
                "only_cold": sorted(ka.keys() - kb.keys()),
                "only_clone": sorted(kb.keys() - ka.keys()),
            }
        elif f == "etc.txt":
            ha = {line.split("  ", 1)[1]: line.split("  ", 1)[0] for line in a if "  " in line}
            hb = {line.split("  ", 1)[1]: line.split("  ", 1)[0] for line in b if "  " in line}
            report[f] = {
                "changed": sorted(k for k in ha.keys() & hb.keys() if ha[k] != hb[k]),
                "only_cold": sorted(ha.keys() - hb.keys()),
                "only_clone": sorted(hb.keys() - ha.keys()),
            }
        else:
            oa, ob = diff_sets(a, b)
            report[f] = {"only_cold": oa, "only_clone": ob}
    return report


def main():
    d = Path(sys.argv[1])
    cold = d / "cold"
    out = {}
    for clone in sorted(p for p in d.iterdir() if p.is_dir() and p.name.startswith("clone")):
        out[clone.name] = compare(cold, clone)
    # A second cold boot, if collected, shows what differs between two fresh boots.
    if (d / "cold2").is_dir():
        out["cold2"] = compare(cold, d / "cold2")
    (d / "diff.json").write_text(json.dumps(out, indent=1))
    for name, rep in out.items():
        print(f"== cold vs {name}")
        for f, r in rep.items():
            n = {k: len(v) for k, v in r.items() if v}
            if n:
                print(f"  {f}: {n}")


if __name__ == "__main__":
    main()
