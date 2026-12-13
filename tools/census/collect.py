#!/usr/bin/env python3
"""Collect complaint census metadata from GitHub, Gitea and Hacker News.

Reads the queries in sources.json and writes:

- data/census/items.csv: one row of metadata per issue, story or comment;
- data/census/queries.csv: every request made, with its result count;
- a text cache outside the repository (see --cache-dir), holding only the
  title and text of each item, for people classifying the items to read.

The CSV files never hold usernames, email addresses or the text of an
issue or comment. Standard library only; see README.md.
"""

import argparse
import csv
import datetime as dt
import html
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
USER_AGENT = "hotstage-complaint-census (+https://github.com/hotstage/hotstage)"

ITEM_FIELDS = [
    "source", "item_id", "kind", "url", "title", "state", "state_reason",
    "created_at", "closed_at", "labels", "reactions", "comments", "points",
    "hn_story_id", "queries",
]
QUERY_FIELDS = ["source", "request", "results", "requested_at"]

log_lock = threading.Lock()
query_log = []


def log_query(source, request, results):
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with log_lock:
        query_log.append({"source": source, "request": request,
                          "results": results, "requested_at": stamp})


def fetch(url, headers=None, attempts=6, data=None):
    """GET (or POST data as JSON) and return (JSON, headers), with backoff."""
    hdrs = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    hdrs.update(headers or {})
    delay = 2.0
    for attempt in range(attempts):
        payload = json.dumps(data).encode() if data is not None else None
        req = urllib.request.Request(url, data=payload, headers=hdrs)
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return json.load(resp), resp.headers
        except urllib.error.HTTPError as err:
            retryable = err.code in (403, 429, 500, 502, 503, 504)
            if not retryable or attempt == attempts - 1:
                raise
            wait = delay
            if err.headers.get("Retry-After"):
                wait = float(err.headers["Retry-After"])
            elif err.headers.get("X-RateLimit-Remaining") == "0":
                reset = int(err.headers.get("X-RateLimit-Reset", "0"))
                wait = max(reset - time.time(), 1) + 1
            print(f"  HTTP {err.code}, retrying in {wait:.0f}s: {url}",
                  file=sys.stderr)
            time.sleep(min(wait, 900))
            delay *= 2
        except (urllib.error.URLError, TimeoutError) as err:
            if attempt == attempts - 1:
                raise
            print(f"  {err}, retrying in {delay:.0f}s", file=sys.stderr)
            time.sleep(delay)
            delay *= 2
    raise RuntimeError("unreachable")


def github_token():
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        return token
    try:
        out = subprocess.run(["gh", "auth", "token"], capture_output=True,
                              text=True, check=True)
        return out.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        sys.exit("Set GITHUB_TOKEN or log in with `gh auth login`.")


def issue_row(source, url, issue, reactions, comments, labels):
    return {
        "source": source,
        "item_id": str(issue["number"]),
        "kind": "issue",
        "url": url,
        "title": issue["title"].strip(),
        "state": issue["state"],
        "state_reason": issue.get("state_reason") or "",
        "created_at": issue["created_at"],
        "closed_at": issue.get("closed_at") or "",
        "labels": ";".join(sorted(labels)),
        "reactions": reactions,
        "comments": comments,
        "points": "",
        "hn_story_id": "",
        "queries": "",
    }


GITHUB_QUERY = """
query($owner: String!, $name: String!, $cursor: String) {
  repository(owner: $owner, name: $name) {
    issues(first: 100, after: $cursor,
            orderBy: {field: CREATED_AT, direction: ASC}) {
      pageInfo { hasNextPage endCursor }
      nodes {
        number title url state stateReason createdAt closedAt body
        reactions { totalCount }
        comments { totalCount }
        labels(first: 50) { nodes { name } }
      }
    }
  }
}
"""


def collect_github(spec, token):
    """Page through a repository's issues (never pull requests) by GraphQL.

    GitHub's REST issue list now pages by cursor and mixes in pull
    requests, so GraphQL needs far fewer requests for the same data.
    """
    repo = spec["repo"]
    owner, name = repo.split("/")
    headers = {"Authorization": f"Bearer {token}",
                "Content-Type": "application/json"}
    rows, texts, cursor, page_no = [], [], None, 0
    while True:
        page_no += 1
        body = {"query": GITHUB_QUERY,
                "variables": {"owner": owner, "name": name, "cursor": cursor}}
        data, _ = fetch("https://api.github.com/graphql", headers, data=body)
        if data.get("errors"):
            raise RuntimeError(f"{repo}: {data['errors']}")
        issues = data["data"]["repository"]["issues"]
        log_query(repo, f"graphql repository.issues page {page_no} "
                        f"(owner={owner}, name={name}, first=100, "
                        "orderBy=CREATED_AT ASC)", len(issues["nodes"]))
        for issue in issues["nodes"]:
            rest = {"number": issue["number"], "title": issue["title"],
                    "state": issue["state"].lower(),
                    "state_reason": (issue["stateReason"] or "").lower(),
                    "created_at": issue["createdAt"],
                    "closed_at": issue["closedAt"]}
            rows.append(issue_row(
                repo, issue["url"], rest, issue["reactions"]["totalCount"],
                issue["comments"]["totalCount"],
                [label["name"] for label in issue["labels"]["nodes"]]))
            texts.append({"source": repo, "item_id": str(issue["number"]),
                          "title": issue["title"],
                          "text": issue["body"] or ""})
        if not issues["pageInfo"]["hasNextPage"]:
            return rows, texts
        cursor = issues["pageInfo"]["endCursor"]


def collect_gitea(spec, pool):
    host, repo = spec["host"], spec["repo"]
    source = f"{host}/{repo}"
    base = (f"https://{host}/api/v1/repos/{repo}/issues"
            "?state=all&type=issues&limit=50")
    first, resp_headers = fetch(base + "&page=1")
    total = int(resp_headers.get("X-Total-Count", len(first)))
    pages = max(1, -(-total // 50))
    rest = list(pool.map(lambda p: fetch(f"{base}&page={p}")[0],
                          range(2, pages + 1)))
    rows, texts = [], []
    for page_no, page in enumerate([first] + rest, start=1):
        log_query(source, f"{base}&page={page_no}", len(page))
        for issue in page:
            # Gitea counts reactions separately; the list holds none.
            rows.append(issue_row(
                source, issue["html_url"], issue, "", issue["comments"],
                [label["name"] for label in issue["labels"]]))
            texts.append({"source": source, "item_id": str(issue["number"]),
                          "title": issue["title"],
                          "text": issue.get("body") or ""})
    # Fetch reaction counts per issue, concurrently.
    def reactions(row):
        url = (f"https://{host}/api/v1/repos/{repo}/issues/"
                f"{row['item_id']}/reactions")
        data, _ = fetch(url)
        log_query(source, url, len(data or []))
        return len(data or [])
    for row, count in zip(rows, pool.map(reactions, rows)):
        row["reactions"] = count
    return rows, texts


def strip_html(text):
    text = re.sub(r"<p>", "\n\n", text or "")
    text = re.sub(r"<[^>]+>", "", text)
    return html.unescape(text).strip()


HN_API = "https://hn.algolia.com/api/v1/search"


def hn_search(query, tags, lo, hi, out):
    """Fetch every hit in [lo, hi), splitting the window past 1000 hits."""
    params = {"query": query, "tags": tags, "hitsPerPage": 1000,
              "typoTolerance": "false",
              "numericFilters": f"created_at_i>={lo},created_at_i<{hi}"}
    url = HN_API + "?" + urllib.parse.urlencode(params)
    data, _ = fetch(url)
    log_query("hn", url, len(data["hits"]))
    if data["nbHits"] > len(data["hits"]) and hi - lo > 86400:
        mid = (lo + hi) // 2
        hn_search(query, tags, lo, mid, out)
        hn_search(query, tags, mid, hi, out)
        return
    out.extend(data["hits"])


def collect_hn(specs, until_ts):
    found = {}
    for spec in specs:
        hits = []
        hn_search(spec["query"], spec["tags"], 0, until_ts, hits)
        label = f"{spec['tags']}:{spec['query']}"
        for hit in hits:
            entry = found.setdefault(hit["objectID"], {"hit": hit,
                                                        "queries": []})
            entry["queries"].append(label)
    rows, texts = [], []
    for object_id, entry in found.items():
        hit = entry["hit"]
        is_story = "story" in hit.get("_tags", []) and not hit.get("comment_text")
        story_id = hit.get("story_id") or ""
        rows.append({
            "source": "hn",
            "item_id": object_id,
            "kind": "hn_story" if is_story else "hn_comment",
            "url": f"https://news.ycombinator.com/item?id={object_id}",
            "title": (hit.get("title") or "").strip() if is_story else "",
            "state": "",
            "state_reason": "",
            "created_at": hit["created_at"].replace(".000Z", "Z"),
            "closed_at": "",
            "labels": "",
            "reactions": "",
            "comments": (hit.get("num_comments") or 0) if is_story else "",
            "points": (hit.get("points") or 0) if is_story else "",
            "hn_story_id": "" if is_story else str(story_id),
            "queries": ";".join(sorted(entry["queries"])),
        })
        texts.append({
            "source": "hn", "item_id": object_id,
            "title": hit.get("title") or hit.get("story_title") or "",
            "link": hit.get("url") or "",
            "text": strip_html(hit.get("comment_text")
                                or hit.get("story_text") or ""),
        })
    return rows, texts


def write_csv(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    default_cache = Path(os.environ.get("XDG_CACHE_HOME",
                                        Path.home() / ".cache")) / "hotstage-census"
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sources", type=Path, default=HERE / "sources.json")
    parser.add_argument("--out", type=Path, default=REPO / "data" / "census")
    parser.add_argument("--cache-dir", type=Path, default=default_cache,
                        help="where to keep item text for reading "
                              "(never inside the repository)")
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()

    cache = args.cache_dir.resolve()
    if cache.is_relative_to(REPO):
        sys.exit("--cache-dir must be outside the repository.")
    spec = json.loads(args.sources.read_text(encoding="utf-8"))
    until = dt.datetime.fromisoformat(spec["until"].replace("Z", "+00:00"))
    until_iso = until.strftime("%Y-%m-%dT%H:%M:%SZ")
    token = github_token()

    started = time.monotonic()
    rows, texts = [], []
    with ThreadPoolExecutor(args.workers) as pool, \
            ThreadPoolExecutor(len(spec["github"]) + 2) as outer:
        jobs = [outer.submit(collect_github, s, token)
                for s in spec["github"]]
        jobs += [outer.submit(collect_gitea, s, pool) for s in spec["gitea"]]
        jobs.append(outer.submit(collect_hn, spec["hn"],
                                  int(until.timestamp())))
        for job in jobs:
            got_rows, got_texts = job.result()
            rows += got_rows
            texts += got_texts

    keep = {(r["source"], r["item_id"]) for r in rows
            if r["created_at"] < until_iso}
    rows = [r for r in rows if (r["source"], r["item_id"]) in keep]
    texts = [t for t in texts if (t["source"], t["item_id"]) in keep]
    order = lambda r: (r["source"], int(r["item_id"]))
    rows.sort(key=order)
    query_log.sort(key=lambda q: (q["source"], q["request"]))

    write_csv(args.out / "items.csv", ITEM_FIELDS, rows)
    write_csv(args.out / "queries.csv", QUERY_FIELDS, query_log)
    cache.mkdir(parents=True, exist_ok=True)
    with (cache / "texts.jsonl").open("w", encoding="utf-8") as fh:
        for entry in sorted(texts, key=order):
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")

    counts = {}
    for row in rows:
        counts[row["source"]] = counts.get(row["source"], 0) + 1
    for source, count in sorted(counts.items()):
        print(f"{source}: {count}")
    print(f"{len(rows)} items, {len(query_log)} requests, "
          f"{time.monotonic() - started:.1f}s; text cache: {cache}")


if __name__ == "__main__":
    main()
