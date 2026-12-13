#!/usr/bin/env python3
"""Discover candidate repositories for the corpus through GitHub search.

Runs every query in harvest.json: code search for workflow features
(limited to .github/workflows), and repository search by language and
band of stars. Writes:

- data/corpus-harvest/queries.csv: every request, with its result count;
- data/corpus-harvest/candidates.csv: one row per repository found, by
  numeric id, with the queries that found it.

Code search allows about 10 requests a minute, repository search 30; the
two run side by side, each paced to its limit. Takes about 6 minutes.
Standard library only, plus the GitHub CLI; see README.md.
"""

import argparse
import sys
import threading
import time

from common import DATA, GhError, gh_api, load_config, now_utc, write_csv

QUERY_FIELDS = ["kind", "query_id", "query", "page", "total", "results",
                "requested_at"]
CANDIDATE_FIELDS = ["repo_id", "node_id", "found_by"]


class Pacer:
    """Space requests evenly to stay under a per-minute limit."""

    def __init__(self, per_minute):
        self.interval = 60.0 / per_minute
        self.next = 0.0

    def wait(self):
        delay = self.next - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        self.next = time.monotonic() + self.interval


def search(kind, endpoint, query, page, per_page, pacer):
    pacer.wait()
    try:
        data = gh_api(["-X", "GET", f"search/{endpoint}", "-f", f"q={query}",
                        "-f", f"per_page={per_page}", "-f", f"page={page}"])
    except GhError as err:
        print(f"  {kind} query failed: {query}: {err}", file=sys.stderr)
        return None, []
    repos = []
    for item in data.get("items", []):
        repo = item["repository"] if endpoint == "code" else item
        repos.append((repo["id"], repo["node_id"]))
    return data.get("total_count", 0), repos


def run_code_queries(config, log, found, lock):
    settings = config["code_search"]
    pacer = Pacer(9)
    for spec in settings["queries"]:
        query = f'{spec["q"]} {settings["qualifiers"]}'
        for page in range(1, spec["pages"] + 1):
            total, repos = search("code", "code", query, page,
                                  settings["per_page"], pacer)
            record(log, found, lock, "code", spec["id"], query, page, total,
                    repos)
            if total is not None and total <= page * settings["per_page"]:
                break


def run_repo_queries(config, log, found, lock):
    settings = config["repo_search"]
    pacer = Pacer(28)
    for language in settings["languages"]:
        for band in settings["star_bands"]:
            query = (f'language:"{language}" stars:{band} '
                      f'{settings["qualifiers"]}')
            query_id = f"repo:{language}:{band}"
            total, repos = search("repositories", "repositories", query, 1,
                                  settings["per_page"], pacer)
            record(log, found, lock, "repositories", query_id, query, 1,
                    total, repos)


def record(log, found, lock, kind, query_id, query, page, total, repos):
    with lock:
        log.append({"kind": kind, "query_id": query_id, "query": query,
                    "page": page, "total": "" if total is None else total,
                    "results": len(repos), "requested_at": now_utc()})
        for repo_id, node_id in repos:
            entry = found.setdefault(repo_id, {"node_id": node_id,
                                                "found_by": set()})
            entry["found_by"].add(query_id)
    print(f"  {kind} {query_id} p{page}: {len(repos)} of {total}",
          file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.parse_args()
    config = load_config()
    log, found, lock = [], {}, threading.Lock()
    threads = [threading.Thread(target=run, args=(config, log, found, lock))
                for run in (run_code_queries, run_repo_queries)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    log.sort(key=lambda r: (r["kind"], r["requested_at"]))
    write_csv(DATA / "queries.csv", QUERY_FIELDS, log)
    rows = [{"repo_id": repo_id, "node_id": v["node_id"],
              "found_by": ";".join(sorted(v["found_by"]))}
            for repo_id, v in sorted(found.items())]
    write_csv(DATA / "candidates.csv", CANDIDATE_FIELDS, rows)
    print(f"{len(log)} requests, {len(rows)} repositories", file=sys.stderr)


if __name__ == "__main__":
    main()
