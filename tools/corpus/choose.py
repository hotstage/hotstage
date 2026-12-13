#!/usr/bin/env python3
"""Select corpus entries from the screened workflows, towards the targets.

Greedy weighted coverage: each round adds the candidate that does most
for the targets still unmet in harvest.json (features, operating systems,
star bands, ecosystems), within the caps per repository and per owner,
the ecosystem share and the share of entries with secrets. Ties break on
a hash of the candidate, so the same inputs give the same selection.

The reader's decisions in data/corpus-harvest/review.csv override the
automatic screening: excluded workflows leave the pool, and an included
row can set the jobs, trigger, platforms, features and a variant.

Writes data/corpus-harvest/selection.csv, and prints the coverage and the
selected workflows that nobody has read yet. Re-run after each round of
reading until every selected workflow has been read and included.
"""

import argparse
import functools
import hashlib
import re
import sys
from collections import Counter

from common import (DATA, cache_dir, load_config, load_json, names, read_csv,
                    unhash, write_csv)

SELECTION_FIELDS = ["rank", "repo_id", "workflow", "variant", "entry_id",
                    "reviewed", "os", "arm64", "star_band", "language",
                    "features", "secrets"]


def star_band(stars):
    return "<1k" if stars < 1000 else ("1k-10k" if stars < 10000 else ">=10k")


def apply_review(detail, row):
    """A candidate from a screened workflow and the reader's review row."""
    cand = {"key": detail["key"], "variant": "", "detail": detail,
            "features": set(detail.get("features") or []),
            "platforms": [tuple((tuple(p[0]), p[1], p[2], p[3]))
                          for p in detail.get("platforms") or []],
            "secrets": detail.get("secret_names") or [], "reviewed": False}
    if row:
        cand["reviewed"] = row["decision"] == "include"
        cand["variant"] = row.get("variant", "")
        added = set(filter(None, row["features_add"].split(";")))
        removed = set(filter(None, row["features_remove"].split(";")))
        unknown = (added | removed) - set(load_feature_ids())
        if unknown:
            sys.exit(f"review row {detail['key']}: unknown features {sorted(unknown)}")
        cand["features"] = (cand["features"] | added) - removed
        if row.get("secrets"):
            cand["secrets"] = names(row["secrets"])
        if row.get("platforms"):
            cand["platforms"] = [tuple(p.split("|")) for p in
                                  row["platforms"].split(";")]
    oses = {p[1] for p in cand["platforms"]}
    cand.update(
        oses=oses, arm=any(p[2] == "arm64" and p[1] != "macos"
                            for p in cand["platforms"]),
        band=star_band(detail["stars"]), language=detail["language"] or "None",
        owner=detail["owner"].lower(),
        repo=f"{detail['owner']}/{detail['name']}".lower(),
        tie=hashlib.sha1(f"{detail['key']}#{cand['variant']}".encode()).hexdigest())
    return cand


def candidates(details, reviews):
    """Every candidate: eligible workflows, plus included review rows."""
    by_key = {}
    for row in reviews:
        by_key.setdefault(f"{row['repo_id']}:{row['workflow']}", []).append(row)
    pool = []
    passed_over = exhausted(reviews)
    for key, detail in details.items():
        rows = by_key.get(key, [])
        if any(r["decision"] == "exclude" and not r["variant"] for r in rows):
            continue
        included = [r for r in rows if r["decision"] == "include"]
        if included:
            pool += [apply_review(detail, r) for r in included]
        elif (detail["decision"] == "eligible" and not guarded(detail)
              and key.split(":", 1)[0] not in passed_over):
            pool.append(apply_review(detail, None))
    return pool


def exhausted(reviews, limit=3):
    """Repositories whose unread workflows selection passes over.

    These are repositories where the reader excluded `limit` workflows and
    included none: in practice their remaining eligible workflows are
    release, notification and maintenance automation too.
    """
    excluded, included = Counter(), set()
    for row in reviews:
        if row["decision"] == "include":
            included.add(row["repo_id"])
        else:
            excluded[row["repo_id"]] += 1
    return {repo for repo, n in excluded.items() if n >= limit and repo not in included}


def guarded(detail):
    """Whether every covered job requires the original repository.

    Such workflows are almost always skipped anywhere else, so selection
    passes over them unless a reader has included one.
    """
    flags = detail.get("job_flags") or {}
    covered = detail.get("covered") or []
    return bool(covered) and all(
        "repository-guard" in flags.get(job, []) for job in covered)


def score(cand, counts, config, total, pool_counts):
    targets = config["targets"]
    gain = 0.0
    for feature in cand["features"]:
        target = targets["features"].get(feature, targets["feature_default"])
        have = counts["feature"][feature]
        if have < target:
            weight = min(5.0, max(1.0, 4.0 * target / max(pool_counts[feature], 1)))
            gain += weight * (target - have) / target
    for os_name, key in (("macos", "macos"), ("windows", "windows")):
        need = targets["os"][key]
        if os_name in cand["oses"] and counts["os"][os_name] < need:
            gain += 4.0 * (need - counts["os"][os_name]) / need
    need = targets["os"]["arm64-linux-windows"]
    if cand["arm"] and counts["os"]["arm"] < need:
        gain += 4.0 * (need - counts["os"]["arm"]) / need
    band_need = 0.3 * total
    if counts["band"][cand["band"]] < band_need:
        gain += 1.5 * (band_need - counts["band"][cand["band"]]) / band_need
    if counts["language"][cand["language"]] == 0:
        gain += 2.0
    elif counts["language"][cand["language"]] >= 0.1 * total:
        gain -= 2.0
    # Entries with secrets are capped, and once the secrets feature has its
    # entries, avoided.
    secrets_target = targets["features"].get("secrets", targets["feature_default"])
    if cand["secrets"] and counts["feature"]["secrets"] >= secrets_target:
        gain -= 3.0
    gain -= 0.5 * cand["detail"].get("lines", 0) / config["max_workflow_lines"]
    gain -= 0.3 * cand["detail"].get("job_runs", 0) / config["max_jobs"]
    if cand["reviewed"]:
        gain += 0.5
    return gain


def allowed(cand, counts, config, total):
    t = config["targets"]
    return (counts["repo"][cand["repo"]] < config["per_repo"]
            and counts["owner"][cand["owner"]] < config["per_owner"]
            and counts["language"][cand["language"]] < t["ecosystem_max_share"] * total
            and (not cand["secrets"] or counts["secrets"] <
                  (1 - t["secrets_free_min_share"]) * total))


def add(cand, counts):
    counts["repo"][cand["repo"]] += 1
    counts["owner"][cand["owner"]] += 1
    counts["language"][cand["language"]] += 1
    counts["band"][cand["band"]] += 1
    counts["secrets"] += bool(cand["secrets"])
    for feature in cand["features"]:
        counts["feature"][feature] += 1
    for os_name in cand["oses"]:
        counts["os"][os_name] += 1
    counts["os"]["arm"] += cand["arm"]


def hand_entries():
    """Entries written by hand, which count towards the totals and caps."""
    from entries import ENTRIES, MARKER
    found = []
    for path in sorted(ENTRIES.glob("*.yaml")):
        text = path.read_text()
        if MARKER in text:
            continue
        field = lambda name: re.search(rf"^  {name}: (\S+)$", text, re.M).group(1)
        feats = set(re.findall(r"^  - ([a-z0-9-]+)$", text, re.M))
        oses = set(re.findall(r"^    os: (\w+)$", text, re.M))
        arm = bool(re.search(r"os: (linux|windows)\n    arch: arm64", text))
        found.append({"repo": f"{field('owner')}/{field('repo')}".lower(),
                      "owner": field("owner").lower(), "language": "",
                      "band": "", "secrets": [], "features": feats,
                      "oses": oses, "arm": arm})
    return found


def select(pool, config, total):
    counts = {k: Counter() for k in ("repo", "owner", "language", "band",
                                      "feature", "os")}
    counts["secrets"] = 0
    for entry in hand_entries():
        add(entry, counts)
        total -= 1
    pool_counts = Counter(f for c in pool for f in c["features"])
    chosen, seen = [], set()
    while len(chosen) < total:
        best = None
        for cand in pool:
            ident = (cand["key"], cand["variant"])
            if ident in seen or not allowed(cand, counts, config, total):
                continue
            value = (score(cand, counts, config, total, pool_counts), cand["tie"])
            if best is None or value > best[0]:
                best = (value, cand)
        if best is None:
            break
        cand = best[1]
        seen.add((cand["key"], cand["variant"]))
        add(cand, counts)
        chosen.append(cand)
    return chosen, counts


def entry_id(cand):
    from entries import make_id
    return make_id(cand["detail"]["owner"], cand["detail"]["name"],
                    cand["detail"]["workflow"], cand["variant"])


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--unread", type=int, default=40,
                        help="how many unread workflows to list")
    args = parser.parse_args()
    config = load_config()
    details = load_json(cache_dir() / "screen.json", {})
    reviews = unhash(read_csv(DATA / "review.csv"), details)
    pool = candidates(details, reviews)
    chosen, counts = select(pool, config, config["entries"])
    rows = [{"rank": i + 1, "repo_id": c["detail"]["repo_id"],
              "workflow": c["detail"]["workflow"], "variant": c["variant"],
              "entry_id": entry_id(c) if c["reviewed"] else "",
              "reviewed": "yes" if c["reviewed"] else "no",
              "os": ";".join(sorted(c["oses"])),
              "arm64": "yes" if any(p[2] == "arm64" for p in c["platforms"]) else "no",
              "star_band": c["band"], "language": c["language"],
              "features": ";".join(sorted(c["features"])),
              "secrets": len(c["secrets"])} for i, c in enumerate(chosen)]
    write_csv(DATA / "selection.csv", SELECTION_FIELDS, rows)
    targets = config["targets"]
    print(f"pool {len(pool)}, selected {len(chosen)}, "
          f"read {sum(c['reviewed'] for c in chosen)}", file=sys.stderr)
    print(f"os: {dict(counts['os'])}  bands: {dict(counts['band'])}  "
          f"languages: {len(counts['language'])}  secrets: {counts['secrets']}",
          file=sys.stderr)
    short = {f: (counts["feature"][f], t) for f in
              sorted(set(targets["features"]) | set(counts["feature"])
                    | set(load_feature_ids()))
              for t in [targets["features"].get(f, targets["feature_default"])]
              if counts["feature"][f] < t}
    print(f"below target: {short}", file=sys.stderr)
    unread = [c for c in chosen if not c["reviewed"]]
    for cand in unread[:args.unread]:
        print(f"{cand['key']}#{cand['variant']}")


@functools.cache
def load_feature_ids():
    from common import REPO
    text = (REPO / "corpus/features.yaml").read_text()
    return re.findall(r"^  - id: ([a-z0-9-]+)$", text, re.M)


if __name__ == "__main__":
    main()
