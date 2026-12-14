"""Time act (nektos/act) on a workflow folder, from the host.

  act_bench.py <folder with .github/workflows> <label> --runs N [--cold] [--no-pull]

Each run copies the folder into a fresh git repository and runs act with the
medium image. Lines of act's output are timestamped as they arrive. Recorded:
time to act's first step start ("Run Main"), to the job's end, and the wall
time. --cold removes the image and act's action cache first, so the run
includes the image pull and the action downloads.
"""

import argparse
import json
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from bench import load_host, save, summary

IMAGE = "catthehacker/ubuntu:act-latest"
SPIKE = Path.home() / "hotstage-spike"
CACHE = SPIKE / "act-cache"


def git(d, *args):
    subprocess.run(["git", "-C", str(d), *args], check=True, capture_output=True)


def one(src, cold, pull):
    if cold:
        subprocess.run(["docker", "rmi", "-f", IMAGE], capture_output=True)
        shutil.rmtree(CACHE, ignore_errors=True)
    with tempfile.TemporaryDirectory(dir=SPIKE) as tmp:
        repo = Path(tmp) / "repo"
        shutil.copytree(src, repo)
        git(repo, "init", "-q", "-b", "main")
        git(repo, "-c", "user.name=spike", "-c", "user.email=spike@invalid", "add", "-A")
        git(repo, "-c", "user.name=spike", "-c", "user.email=spike@invalid", "commit", "-qm", "x")
        cmd = [
            "act",
            "push",
            "-P",
            f"ubuntu-latest={IMAGE}",
            "--action-cache-path",
            str(CACHE),
            f"--pull={'true' if pull else 'false'}",
            "-C",
            str(repo),
        ]
        t0 = time.monotonic()
        p = subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, stdin=subprocess.DEVNULL
        )
        first_step = end = None
        log = []
        for line in p.stdout:
            t = time.monotonic() - t0
            log.append(f"{t:8.3f} {line.rstrip()}")
            if first_step is None and "Run Main" in line:
                first_step = t
            if "Job succeeded" in line or "Job failed" in line:
                end = t
        rc = p.wait()
        wall = time.monotonic() - t0
    return {
        "rc": rc,
        "first_step": first_step and round(first_step, 3),
        "job_end": end and round(end, 3),
        "wall": round(wall, 3),
        "log_tail": log[-6:],
        "log_head": log[:12],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("label")
    ap.add_argument("--runs", type=int, default=10)
    ap.add_argument("--cold", action="store_true")
    ap.add_argument("--no-pull", action="store_true")
    a = ap.parse_args()
    runs = []
    for i in range(a.runs):
        r = one(Path(a.folder), a.cold, not a.no_pull)
        r["run"], r["host"] = i, load_host()
        print(json.dumps({k: r[k] for k in ("run", "rc", "first_step", "job_end", "wall")}), flush=True)
        runs.append(r)
    ver = subprocess.run(["act", "--version"], capture_output=True, text=True).stdout.strip()
    img = subprocess.run(
        ["docker", "image", "inspect", IMAGE, "--format", "{{.Id}} {{.Size}} {{index .RepoDigests 0}}"],
        capture_output=True,
        text=True,
    ).stdout.strip()
    save(
        f"act-{a.label}",
        {
            "act": ver,
            "image": img,
            "cold": a.cold,
            "pull": not a.no_pull,
            "runs": runs,
            "summary": summary(runs, ["first_step", "job_end", "wall"]),
        },
    )
    print(json.dumps(summary(runs, ["first_step", "job_end", "wall"]), indent=1))


if __name__ == "__main__":
    main()
