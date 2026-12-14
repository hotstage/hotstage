"""The few GitHub REST calls the spike needs: just-in-time (JIT) runner
configs for a repository, runner removal, workflow dispatch and run status.

Endpoints and fields as documented at docs.github.com (REST API version
2026-03-10), checked on 2026-12-13. The token comes from GH_TOKEN and is
never written anywhere.
"""

import json
import os
import time
import urllib.error
import urllib.request

API = "https://api.github.com"
REPO = os.environ.get("HS_SPIKE_REPO", "hotstage/vm-fork-spike")
HEADERS = {
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2026-03-10",
    "User-Agent": "hotstage-spike",
}


def call(method, path, body=None, ok=(200, 201, 204)):
    req = urllib.request.Request(
        API + path, method=method, data=json.dumps(body).encode() if body is not None else None
    )
    for k, v in HEADERS.items():
        req.add_header(k, v)
    req.add_header("Authorization", "Bearer " + os.environ["GH_TOKEN"])
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                text = r.read().decode()
                if r.status not in ok:
                    raise RuntimeError(f"{method} {path}: {r.status}")
                return json.loads(text) if text else None
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503) and attempt < 4:
                time.sleep(2**attempt)
                continue
            raise RuntimeError(f"{method} {path}: {e.code} {e.read().decode()[:300]}") from e
    raise RuntimeError("unreachable")


def jit_config(name, labels):
    """Register a JIT runner; returns (runner id, encoded JIT config)."""
    r = call(
        "POST",
        f"/repos/{REPO}/actions/runners/generate-jitconfig",
        {"name": name, "runner_group_id": 1, "labels": labels, "work_folder": "_work"},
    )
    return r["runner"]["id"], r["encoded_jit_config"]


def delete_runner(runner_id):
    try:
        call("DELETE", f"/repos/{REPO}/actions/runners/{runner_id}")
    except RuntimeError as e:
        if ": 404" not in str(e):
            raise


def list_runners():
    out, page = [], 1
    while True:
        r = call("GET", f"/repos/{REPO}/actions/runners?per_page=100&page={page}")
        out += r["runners"]
        if len(r["runners"]) < 100:
            return out
        page += 1


def dispatch(workflow, ref, inputs):
    """workflow_dispatch; under 2026-03-10 the reply carries the run id."""
    r = call("POST", f"/repos/{REPO}/actions/workflows/{workflow}/dispatches", {"ref": ref, "inputs": inputs})
    return r["workflow_run_id"]


def run(run_id):
    return call("GET", f"/repos/{REPO}/actions/runs/{run_id}")


def jobs(run_id):
    return call("GET", f"/repos/{REPO}/actions/runs/{run_id}/jobs?filter=all")["jobs"]
