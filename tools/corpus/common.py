"""Shared helpers for the corpus harvest: GitHub access, cache, YAML, CSV.

All GitHub access goes through the authenticated GitHub CLI (`gh api`),
with retries and backoff on rate limits. Workflow and action texts are
cached outside the repository, never in it. Standard library only, plus
the `gh` and mikefarah's `yq` (version 4) programs; see README.md.
"""

import csv
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
DATA = REPO / "data" / "corpus-harvest"
CONFIG = HERE / "harvest.json"


def load_config():
    return json.loads(CONFIG.read_text())


def cache_dir():
    """The text cache: ~/.cache/hotstage-corpus, or HOTSTAGE_CORPUS_CACHE.

    Refuses a path inside the repository, so that no workflow text is
    ever committed.
    """
    path = Path(os.environ.get("HOTSTAGE_CORPUS_CACHE")
                or Path.home() / ".cache" / "hotstage-corpus").resolve()
    if path == REPO or REPO in path.parents:
        sys.exit(f"The cache must be outside the repository: {path}")
    path.mkdir(parents=True, exist_ok=True)
    return path


def now_utc():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class GhError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def gh_api(args, attempts=6, stdin=None):
    """Run `gh api ARGS` and return its parsed JSON output.

    Retries on secondary rate limits, server errors and timeouts, with
    exponential backoff; waits for the reset on an exhausted rate limit.
    Raises GhError for other failures, such as 404.
    """
    delay = 5.0
    for attempt in range(attempts):
        proc = subprocess.run(["gh", "api", "--include", *args],
                              input=stdin, capture_output=True, text=True,
                              timeout=180)
        head, _, body = proc.stdout.partition("\r\n\r\n")
        if not body and "\n\n" in proc.stdout:
            head, _, body = proc.stdout.partition("\n\n")
        status_line = head.splitlines()[0] if head else ""
        status = int(status_line.split()[1]) if status_line[:4] == "HTTP" \
            else (0 if proc.returncode else 200)
        headers = {}
        for line in head.splitlines()[1:]:
            name, _, value = line.partition(":")
            headers[name.strip().lower()] = value.strip()
        if 0 < status < 400:
            # GraphQL answers 200 with partial data and "errors" when part
            # of a query fails, such as a path that doesn't exist; gh then
            # exits non-zero. Keep the partial data.
            try:
                data = json.loads(body) if body.strip() else None
            except ValueError:
                data = None
            if isinstance(data, dict) and data.get("errors") and \
                    not data.get("data"):
                kinds = {e.get("type") for e in data["errors"]}
                if "RATE_LIMITED" in kinds and attempt < attempts - 1:
                    time.sleep(60)
                    continue
                raise GhError(status, f"gh api {' '.join(args[:3])}: "
                              f"{data['errors'][0].get('message', '')[:300]}")
            if proc.returncode == 0 or isinstance(data, dict):
                return data
        retryable = status in (0, 403, 429, 500, 502, 503, 504)
        message = (proc.stderr or body).strip()[:300]
        if status == 403 and "rate limit" not in message.lower() and \
                headers.get("x-ratelimit-remaining") != "0":
            retryable = False
        if not retryable or attempt == attempts - 1:
            raise GhError(status, f"gh api {' '.join(args[:3])}: {message}")
        wait = delay
        if headers.get("retry-after"):
            wait = float(headers["retry-after"]) + 1
        elif headers.get("x-ratelimit-remaining") == "0":
            wait = max(int(headers.get("x-ratelimit-reset", "0"))
                        - time.time(), 1) + 2
        print(f"  HTTP {status}, retrying in {wait:.0f}s", file=sys.stderr)
        time.sleep(min(wait, 900))
        delay *= 2
    raise RuntimeError("unreachable")


def graphql(query, variables=None, attempts=6):
    payload = json.dumps({"query": query, "variables": variables or {}})
    return gh_api(["graphql", "--input", "-"], stdin=payload,
                  attempts=attempts)


def pool_map(func, items, workers=6):
    """Map func over items with a bounded thread pool, keeping order."""
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(func, items))


def sha1(text):
    return hashlib.sha1(text.encode("utf-8", "surrogatepass")).hexdigest()


_yq_lock = threading.Lock()


def yq_path():
    path = os.environ.get("YQ", "yq")
    with _yq_lock:
        out = subprocess.run([path, "--version"], capture_output=True,
                              text=True).stdout
    if "mikefarah/yq" not in out or " v4." not in out:
        sys.exit(f"{path} isn't mikefarah's yq version 4; set YQ to its path")
    return path


def parse_yaml_texts(texts):
    """Parse YAML texts with yq, in bulk. Returns {key: object or None}.

    texts maps a key to YAML text. Anchors and merge keys are expanded.
    A text that yq can't parse maps to None.
    """
    yq = yq_path()
    result = {}
    with tempfile.TemporaryDirectory() as tmp:
        files = {}
        for i, (key, text) in enumerate(texts.items()):
            path = Path(tmp) / f"{i}.yml"
            path.write_text(text)
            files[str(path)] = key

        def run(batch):
            proc = subprocess.run(
                [yq, "-o=json", "-I=0",
                  'explode(.) | {"f": filename, "d": .}', *batch],
                capture_output=True, text=True, timeout=300)
            if proc.returncode != 0:
                return None
            out = {}
            for line in proc.stdout.splitlines():
                if line.strip():
                    item = json.loads(line)
                    out.setdefault(item["f"], item["d"])
            return out

        names = list(files)
        batches = [names[i:i + 200] for i in range(0, len(names), 200)]
        for batch, parsed in zip(batches, pool_map(run, batches, workers=8)):
            if parsed is None:
                parsed = {}
                for name in batch:
                    one = run([name])
                    parsed[name] = None if one is None else one.get(name)
            for name in batch:
                result[files[name]] = parsed.get(name)
    return result


def write_csv(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields,
                                lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def read_csv(path):
    if not Path(path).exists():
        return []
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def load_json(path, default=None):
    path = Path(path)
    return json.loads(path.read_text()) if path.exists() else default


def save_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, sort_keys=True))
    tmp.replace(path)


def names(field):
    """A review row's list of names, separated by `;`: `-` means none."""
    return [] if field == "-" else field.split(";")
