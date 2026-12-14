#!/usr/bin/env python3
"""Count the corpus subsets that the parity targets apply to.

Reads every entry in corpus/entries/, reads each entry's workflow at its
pinned commit (and the reusable workflows and local actions its covered
jobs use), expands matrices the same way screen.py does, and counts, per
operating system and architecture and per phase scope: entries (slices),
jobs and job units (matrix legs). It also lists the entries that need
/dev/kvm, or WSL 2 on Windows, inside the job. See
docs/parity/targets.md.

The feature-to-phase mapping below is the one targets.md records. Every
feature in corpus/features.yaml must be in it.

Usage, from the repository root:

    python3 tools/corpus/subsets.py               # print the tables
    python3 tools/corpus/subsets.py --write FILE  # replace them in FILE
    python3 tools/corpus/subsets.py --check FILE  # exit 1 if FILE differs

The tables go between the lines `<!-- subsets:start -->` and
`<!-- subsets:end -->`. Texts are cached outside the repository, in the
harvest's cache (common.cache_dir), so a second run needs no network.
"""

import argparse
import json
import re
import subprocess
import sys
from collections import defaultdict

from common import REPO, cache_dir, graphql, load_json, pool_map, save_json, \
    parse_yaml_texts, yq_path
from detect import expand_matrix, platform_of, resolve

PHASES = {
    3: ["matrix", "matrix-include-exclude", "conditionals", "status-functions",
        "continue-on-error", "timeouts", "permissions", "background-steps",
        "run-defaults", "shell-pwsh", "shell-powershell", "shell-cmd",
        "shell-python", "shell-sh", "custom-shell", "workflow-commands",
        "step-outputs", "github-env", "github-path", "step-summary",
        "javascript-action", "docker-action", "composite-action",
        "local-action", "expression-functions", "hash-files", "event-payload",
        "event-filters", "dispatch-inputs", "local-run-guard", "git-history",
        "git-submodules", "git-lfs", "secrets", "variables", "docker-in-job",
        "setup-toolchain", "preinstalled-tools", "system-packages"],
    4: ["artifacts", "cache", "services", "container-job"],
    5: ["job-dependencies", "job-outputs", "dynamic-matrix", "matrix-controls",
        "reusable-workflow", "concurrency", "environments"],
    8: ["github-token-api", "oidc"],
}
PHASE_OF = {f: p for p, fs in PHASES.items() for f in fs}

# Other readings of the mapping, to show how much the Phase 3 subset
# depends on them: (label, {feature: phase}).
ALTERNATIVES = [
    ("Static matrices in Phase 5", {"matrix": 5, "matrix-include-exclude": 5}),
    ("`github-token-api` in Phase 3", {"github-token-api": 3}),
    ("`permissions` in Phase 8", {"permissions": 8}),
]

# What makes a job need hardware virtualisation inside the job: /dev/kvm
# on Linux (accelerated virtual machines, such as the Android emulator), or
# WSL 2 or Hyper-V on Windows. QEMU user-mode emulation (binfmt,
# docker/setup-qemu-action) needs neither.
NESTED = {
    "/dev/kvm": re.compile(
        r"/dev/kvm|\bkvm\b|android-emulator-runner|emulator\s+-avd|"
        r"-enable-kvm|-accel\s+kvm|--driver[= ]?(kvm2?|virtualbox)|"
        r"\bvagrant\b|\blibvirt|firecracker", re.I),
    "WSL 2 or Hyper-V": re.compile(
        r"\bwsl(\.exe)?\s+--(update|install|import)|setup-wsl|Hyper-V", re.I),
}

PLATFORMS = [
    ("linux", "x64"), ("linux", "arm64"), ("macos", "arm64"),
    ("macos", "x64"), ("windows", "x64"), ("windows", "arm64"),
]
# The order of the phase scope table's columns.
ORDER = [
    ("linux", "x64"), ("macos", "arm64"), ("windows", "x64"),
    ("linux", "arm64"), ("macos", "x64"), ("windows", "arm64"),
]
NAMES = {
    ("linux", "x64"): "Linux x64", ("linux", "arm64"): "Linux arm64",
    ("macos", "arm64"): "macOS arm64", ("macos", "x64"): "macOS x64",
    ("windows", "x64"): "Windows x64", ("windows", "arm64"): "Windows arm64",
}
# Workflow syntax that parity-spec/2 doesn't cover yet (open-questions.md,
# "Not yet covered"), matched in the texts an entry's covered jobs use.
# Step keywords count only with a value on the same line, or as a list
# item (`- parallel:`), so that a job called `cancel` doesn't count. The
# lockfile is .github/workflows/actions.lock, which `gh actions-lock`
# writes (https://gh.io/actions-lockfile); `*.lock.yml` files are compiled
# agentic workflows, not lockfiles.
NEW_SYNTAX = {
    "step `background`, `parallel`, `wait`, `wait-all`, `cancel`": re.compile(
        r"^\s*-\s+(background|parallel|wait|wait-all|cancel):|"
        r"^\s*(background|parallel|wait|wait-all|cancel):[ \t]*[^\s#]", re.M),
    "`$/` self-repository reference": re.compile(
        r"^\s*(-\s+)?uses:\s*['\"]?\$/", re.M),
    "`cache-mode`": re.compile(r"^\s*cache-mode:", re.M),
    "concurrency `queue: max`": re.compile(r"^\s*queue:\s*['\"]?max", re.M),
}
LOCKFILE = re.compile(r"^actions\.lock$")
MIN_ENTRIES = 30
REUSABLE = re.compile(r"^([\w.-]+)/([\w.-]+)/(\.github/workflows/[^@]+)@(.+)$")


def load_entries():
    files = sorted((REPO / "corpus" / "entries").glob("*.yaml"))
    proc = subprocess.run([yq_path(), "-o=json", "-I=0", ".", *map(str, files)],
                          capture_output=True, text=True, check=True)
    return [json.loads(line) for line in proc.stdout.splitlines() if line]


class Texts:
    """Blob texts by (owner, repo, ref, path), from the cache or GitHub."""

    def __init__(self):
        self.path = cache_dir() / "subsets.json"
        self.data = load_json(self.path, {})

    def get(self, wanted):
        keys = sorted({"|".join(w) for w in wanted} - set(self.data))
        batches = [keys[i:i + 25] for i in range(0, len(keys), 25)]
        for found in pool_map(self.fetch, batches, workers=4):
            self.data.update(found)
        if keys:
            save_json(self.path, self.data)
        return {w: self.data["|".join(w)] for w in wanted}

    @staticmethod
    def fetch(batch):
        parts = []
        for i, key in enumerate(batch):
            owner, repo, ref, path = key.split("|")
            parts.append(
                f"r{i}: repository(owner: {json.dumps(owner)}, name: "
                f"{json.dumps(repo)}) {{ object(expression: "
                f"{json.dumps(f'{ref}:{path}')}) {{ ... on Blob {{ text }} "
                "... on Tree { entries { name } } } }")
        data = (graphql("query { " + " ".join(parts) + " }") or {}).get("data") or {}
        out = {}
        for i, key in enumerate(batch):
            obj = (data.get(f"r{i}") or {}).get("object") or {}
            if "entries" in obj:
                # A folder: its file names, one per line.
                out[key] = "\n".join(e["name"] for e in obj["entries"])
            else:
                out[key] = obj.get("text")
        return out


def callee_ref(uses, owner, repo, sha):
    uses = uses.strip()
    if uses.startswith("./"):
        return (owner, repo, sha, uses[2:])
    m = REUSABLE.match(uses)
    return (m.group(1), m.group(2), m.group(4), m.group(3)) if m else None


def local_actions(job):
    found = set()
    for step in job.get("steps") or []:
        uses = str((step or {}).get("uses", "")).strip()
        if uses.startswith("./"):
            base = uses[2:].rstrip("/")
            found |= {f"{base}/action.yml", f"{base}/action.yaml"}
    return found


def units(job, combos_in, inputs, docs, owner, repo, sha, depth=0):
    """Job units of one job: [(path suffix, os, arch) or (suffix, None, why)]."""
    combos = expand_matrix(job.get("strategy"))
    if combos is None:
        return [("", None, "matrix built at run time")]
    out = []
    if isinstance(job.get("uses"), str):
        ref = callee_ref(job["uses"], owner, repo, sha)
        callee = docs.get(ref) if ref else None
        if not isinstance(callee, dict) or depth > 3:
            return [("", None, "reusable workflow not read")]
        defaults = {}
        on = callee.get("on") if isinstance(callee.get("on"), dict) else {}
        for name, spec in ((on.get("workflow_call") or {}).get("inputs") or {}).items():
            if isinstance(spec, dict) and "default" in spec:
                defaults[name] = spec["default"]
        for combo in combos:
            args = dict(defaults)
            for name, value in (job.get("with") or {}).items():
                args[name] = resolve(value, combo, inputs) \
                    if isinstance(value, str) else value
            for cid, cjob in (callee.get("jobs") or {}).items():
                for sub, os_, arch in units(cjob or {}, None, args, docs,
                                            ref[0], ref[1], ref[2], depth + 1):
                    out.append((f"/{cid}{sub}", os_, arch))
        return out
    for combo in combos:
        platform, why = platform_of(resolve(job.get("runs-on"), combo, inputs))
        out.append(("", None, why) if why else ("", platform[1], platform[2]))
    return out


def analyse(entries, texts):
    """Per entry: features, phase scope, job units by platform, KVM need."""
    fields = ("owner", "repo", "commit")
    src = {e["id"]: tuple(e["source"][k] for k in fields) for e in entries}
    wanted = {e["id"]: src[e["id"]] + (e["workflow"],) for e in entries}
    got = texts.get(set(wanted.values()))
    docs = parse_yaml_texts({k: v for k, v in got.items() if v})
    result, more = {}, set()
    for e in entries:
        doc = docs.get(wanted[e["id"]]) or {}
        covered = list(doc.get("jobs") or {}) if e["jobs"] == "all" else e["jobs"]
        o, r, s = src[e["id"]]
        for jid in covered:
            job = (doc.get("jobs") or {}).get(jid) or {}
            if isinstance(job.get("uses"), str):
                ref = callee_ref(job["uses"], o, r, s)
                if ref:
                    more.add(ref)
            more |= {(o, r, s, p) for p in local_actions(job)}
    trees = {e["id"]: src[e["id"]] + (".github/workflows",) for e in entries}
    more |= set(trees.values())
    got.update(texts.get(more))
    # Reusable workflows can call others; one more level is read on demand.
    docs.update(parse_yaml_texts({k: v for k, v in got.items()
                                  if v and k not in docs}))
    for e in entries:
        o, r, s = src[e["id"]]
        doc = docs.get(wanted[e["id"]]) or {}
        covered = list(doc.get("jobs") or {}) if e["jobs"] == "all" else e["jobs"]
        legs, unknown, texts_used = [], [], [got.get(wanted[e["id"]]) or ""]
        for jid in covered:
            job = (doc.get("jobs") or {}).get(jid) or {}
            for sub, os_, arch in units(job, None, {}, docs, o, r, s):
                (legs if os_ else unknown).append((f"{jid}{sub}", os_, arch))
            if isinstance(job.get("uses"), str):
                texts_used.append(got.get(callee_ref(job["uses"], o, r, s)) or "")
            texts_used += [got.get((o, r, s, p)) or "" for p in local_actions(job)]
        syntax = [name for name, pattern in NEW_SYNTAX.items()
                  if any(pattern.search(text) for text in texts_used)]
        names = (got.get(trees[e["id"]]) or "").splitlines()
        if any(LOCKFILE.search(name) for name in names):
            syntax.append("workflow lockfile")
        kvm = {}
        for need, pattern in NESTED.items():
            found = {
                m.group(0) for text in texts_used
                for m in pattern.finditer(text)
            }
            if found:
                kvm[need] = sorted(found)
        result[e["id"]] = {
            "features": e.get("features") or [], "legs": legs,
            "unknown": unknown, "kvm": kvm, "syntax": syntax,
            "platforms": {(p["os"], p["arch"]) for p in e["platforms"]},
            "active": e["status"]["state"] == "active",
        }
    return result


def scope(features, moves=None):
    phase_of = {**PHASE_OF, **(moves or {})}
    return max([3] + [phase_of[f] for f in features])


def slices(data, platform, keep=lambda d: True):
    """Entries with job units on a platform: (entries, jobs, legs)."""
    n = jobs = legs = 0
    for d in data.values():
        mine = [leg for leg in d["legs"] if (leg[1], leg[2]) == platform]
        if not mine and not (d["unknown"] and platform in d["platforms"]):
            continue
        if not keep(d):
            continue
        n += 1
        jobs += len({leg[0].split("/")[0] for leg in mine})
        legs += len(mine)
    return n, jobs, legs


def flag(n):
    if n >= MIN_ENTRIES:
        return "no"
    return f"indicative only: needs {MIN_ENTRIES - n} more"


def row(cells):
    return "| " + " | ".join(str(c) for c in cells) + " |"


def render(data):
    data = {k: v for k, v in data.items() if v["active"]}
    out = ["### Feature-to-phase mapping", ""]
    out += [row(["Phase", "Features"]), row(["---", "---"])]
    for phase, features in PHASES.items():
        out.append(row([phase, ", ".join(f"`{f}`" for f in features)]))
    out += ["", "### By operating system and architecture", "",
            row(["OS", "Arch", "Entries", "Jobs", "Job units (legs)"]),
            row(["---", "---", "---:", "---:", "---:"])]
    for os_, arch in PLATFORMS:
        out.append(row([os_, arch, *slices(data, (os_, arch))]))
    total_legs = sum(len(d["legs"]) for d in data.values())
    out += ["", f"All active entries: {len(data)}, with {total_legs} job units "
            "whose platform is known.", "",
            "### By phase scope", "",
            row(["Phase scope", *(NAMES[p] for p in ORDER)]),
            row(["---"] + ["---:"] * 6)]
    for phase in PHASES:
        def keep(d, ph=phase):
            return scope(d["features"]) == ph
        cells = [" / ".join(map(str, slices(data, p, keep))) for p in ORDER]
        out.append(row([phase, *cells]))
    out += ["", "Each cell: entries / jobs / job units.", "",
            "### Target subsets", "",
            row(["Target", "Subset", "Entries", "Jobs", "Job units", "Flag"]),
            row(["---", "---", "---:", "---:", "---:", "---"])]
    lx, ma, wx = ("linux", "x64"), ("macos", "arm64"), ("windows", "x64")
    targets = [
        ("Phase 3", "Linux x64, features in Phase 3", lx, lambda d: scope(d["features"]) <= 3),
        ("Phase 4", "Linux x64, features in Phases 3-4", lx, lambda d: scope(d["features"]) <= 4),
        ("Phase 5", "Linux x64, no Phase 8 features", lx, lambda d: scope(d["features"]) <= 5),
        ("Phase 6", "macOS arm64, all", ma, lambda d: True),
        ("Phase 7", "Windows x64, all", wx, lambda d: True),
        ("1.0", "Linux x64, all", lx, lambda d: True),
        ("1.0", "macOS arm64, all", ma, lambda d: True),
        ("1.0", "Windows x64, all", wx, lambda d: True),
    ]
    for name, label, platform, keep in targets:
        n, jobs, legs = slices(data, platform, keep)
        out.append(row([name, label, n, jobs, legs, flag(n)]))
    oidc = [d for d in data.values() if "oidc" in d["features"]]
    out.append(row(["Phase 8", "entries with `oidc`, any platform", len(oidc),
                    sum(len({leg[0].split("/")[0] for leg in d["legs"]}) for d in oidc),
                    sum(len(d["legs"]) for d in oidc), flag(len(oidc))]))
    out += ["", "### Other readings of the mapping", "",
            row(["Reading", "Phase 3 subset", "Phase 3-4 subset"]),
            row(["---", "---:", "---:"])]
    for label, moves in ALTERNATIVES:
        out.append(row([label, slices(data, lx, lambda d: scope(d["features"], moves) <= 3)[0],
                        slices(data, lx, lambda d: scope(d["features"], moves) <= 4)[0]]))
    unknown = sorted(k for k, d in data.items() if d["unknown"])
    out += ["", "### Job units that can't be counted from the workflow", ""]
    out += [f"- `{k}`: " + "; ".join(sorted({f"{u[0]} ({u[2]})" for u in data[k]["unknown"]}))
            for k in unknown] or ["None."]
    out += ["", "### Entries that need virtualisation inside the job", "",
            row(["Entry", "Needs", "Platforms", "Matched"]),
            row(["---", "---", "---", "---"])]
    for k in sorted(k for k, d in data.items() if d["kvm"]):
        plats = ", ".join(sorted(f"{o} {a}" for o, a in data[k]["platforms"]))
        for need, found in data[k]["kvm"].items():
            out.append(row([f"`{k}`", need, plats,
                            ", ".join(f"`{m}`" for m in found)]))
    out += ["", "### Workflow syntax not covered yet", "",
            row(["Syntax", "Entries"]), row(["---", "---"])]
    for name in [*NEW_SYNTAX, "workflow lockfile"]:
        users = sorted(k for k, d in data.items() if name in d["syntax"])
        out.append(row([name, ", ".join(f"`{k}`" for k in users) or "none"]))
    anyone = sum(1 for d in data.values() if d["syntax"])
    out += ["", f"Entries that use any of them: {anyone}."]
    return "\n".join(out) + "\n"


def splice(text, block):
    start, end = "<!-- subsets:start -->\n", "<!-- subsets:end -->"
    if start not in text or end not in text:
        sys.exit("The file has no subsets:start and subsets:end markers")
    head, rest = text.split(start, 1)
    return head + start + "\n" + block + "\n" + end + rest.split(end, 1)[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--write", metavar="FILE")
    group.add_argument("--check", metavar="FILE")
    args = parser.parse_args()
    entries = load_entries()
    text = (REPO / "corpus/features.yaml").read_text()
    known = set(re.findall(r"^\s*- id: (\S+)", text, re.M))
    if known != set(PHASE_OF):
        missing, extra = known - set(PHASE_OF), set(PHASE_OF) - known
        sys.exit(
            f"Features without a phase: {sorted(missing)}; "
            f"phases for unknown features: {sorted(extra)}")
    block = render(analyse(entries, Texts()))
    if not (args.write or args.check):
        print(block, end="")
        return
    path = REPO / (args.write or args.check)
    new = splice(path.read_text(), block)
    if args.write:
        path.write_text(new)
    elif new != path.read_text():
        sys.exit(f"{path.name} doesn't match the script's output; run --write")


if __name__ == "__main__":
    main()
